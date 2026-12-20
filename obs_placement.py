"""Preserve a banner's preferred canvas centre on browser-source resizing.

Only direct, unlocked, uncropped, unbounded, non-flipped scene items are moved.
Quality changes use a separate scale-compensation path, preserving locks and group-relative position.
"""
import math

def _number(value):
    if type(value) not in (int,float) or not math.isfinite(value):raise ValueError("Invalid transform")
    return float(value)

def geometry(t,size):
    """Return centre offset from OBS position and rotated rectangle half-extents."""
    if t.get("boundsType")!="OBS_BOUNDS_NONE" or any(t.get(k,0)!=0 for k in ("cropLeft","cropRight","cropTop","cropBottom")):
        raise ValueError("Cropped or bounded scene item")
    sx,sy=_number(t["scaleX"]),_number(t["scaleY"])
    if sx<=0 or sy<=0:raise ValueError("Flipped or collapsed scene item")
    a=t["alignment"]
    if type(a) is not int or a not in (0,1,2,4,5,6,8,9,10):raise ValueError("Invalid alignment")
    w,h=_number(size[0])*sx,_number(size[1])*sy
    if w<=0 or h<=0:raise ValueError("Invalid dimensions")
    # OBS's anchor uses integer scaled dimensions and integer half division.
    ax=int(w) if a&2 else 0 if a&1 else int(w)//2
    ay=int(h) if a&8 else 0 if a&4 else int(h)//2
    r=math.radians(_number(t["rotation"])%360);c,s=math.cos(r),math.sin(r)
    dx,dy=w/2-ax,h/2-ay
    return (c*dx-s*dy,s*dx+c*dy),(abs(c)*w/2+abs(s)*h/2,abs(s)*w/2+abs(c)*h/2)

def centre(t,size):
    offset,_=geometry(t,size)
    return (_number(t["positionX"])+offset[0],_number(t["positionY"])+offset[1])

def target_position(t,size,preferred,canvas):
    offset,half=geometry(t,size)
    def clamp(value,extent,limit):
        return limit/2 if 2*extent>limit else max(extent,min(limit-extent,value))
    target=tuple(clamp(preferred[i],half[i],canvas[i]) for i in range(2))
    return tuple(round(target[i]-offset[i],4) for i in range(2)),any(half[i]*2>canvas[i]+.001 for i in range(2))

def transform_key(t,size):
    # Full placement context; a manual edit establishes a new preferred centre.
    geometry(t,size)
    return (tuple(size),t["alignment"],round(t["rotation"]%360,5),round(t["scaleX"],6),round(t["scaleY"],6))

def same_position(t,p,tolerance=.75):
    return abs(t["positionX"]-p[0])<=tolerance and abs(t["positionY"]-p[1])<=tolerance

class PlacementManager:
    def __init__(self):self.memory={};self.last_message="";self.quality_faults={}
    def clear(self):self.memory.clear();self.last_message="";self.quality_faults.clear()
    def capture(self,client,source,old_size,new_size,ratio=1,keep=True):
        """Snapshot all direct occurrences in the current main canvas collection."""
        collection=client.request("GetSceneCollectionList").get("currentSceneCollectionName")
        video=client.request("GetVideoSettings")
        canvas=(_number(video["baseWidth"]),_number(video["baseHeight"]))
        if not collection or min(canvas)<=0:raise ValueError("OBS canvas unavailable")
        scenes=client.request("GetSceneList").get("scenes",[])
        plans=[];skipped=0
        visited=set();reasons=[]
        def inspect(scene_ref,scene_id,group=False):
            nonlocal skipped
            if scene_id in visited:return
            visited.add(scene_id)
            kind="GetGroupSceneItemList" if group else "GetSceneItemList"
            for item in client.request(kind,scene_ref).get("sceneItems",[]):
                if item.get("isGroup"):
                    if ratio!=1:
                        name=item.get("sourceName")
                        if not isinstance(name,str):raise ValueError("Group name unavailable")
                        ref={"sceneName":name}
                        inspect(ref,"group:"+name,True)
                    continue
                if item.get("sourceName")!=source:continue
                locked=bool(item.get("sceneItemLocked"))
                if locked and ratio==1:
                    skipped+=1;reasons.append("locked source");continue
                id=item.get("sceneItemId")
                if type(id) is not int:skipped+=1;reasons.append("missing scene item ID");continue
                ref={**scene_ref,"sceneItemId":id}
                t=client.request("GetSceneItemTransform",ref)["sceneItemTransform"]
                try:
                    key=(collection,scene_id,id,item.get("sourceUuid") or source)
                    signature=transform_key(t,old_size)
                    old=self.memory.get(key)
                    preferred=old["preferred"] if old and old["signature"]==signature and old["canvas"]==canvas and same_position(t,old["position"]) else centre(t,old_size)
                    scaled={**t,"scaleX":t["scaleX"]*ratio,"scaleY":t["scaleY"]*ratio}
                    target_position(scaled,new_size,preferred,canvas)
                except (ValueError,KeyError,TypeError) as e:
                    skipped+=1;reasons.append(str(e));continue
                plans.append({"ref":ref,"sceneRef":scene_ref,"sceneId":scene_id,"source":source,"sourceUuid":item.get("sourceUuid"),"key":key,
                              "old":t,"oldSize":old_size,"newSize":new_size,"preferred":preferred,"ratio":ratio,"keep":keep and not group and not locked,
                              "group":group,"locked":locked})
        for scene in scenes:
            name=scene.get("sceneName")
            if not isinstance(name,str):continue
            scene_id=scene.get("sceneUuid") or name
            scene_ref={"sceneUuid":scene["sceneUuid"]} if scene.get("sceneUuid") else {"sceneName":name}
            inspect(scene_ref,scene_id)
        return {"collection":collection,"canvas":canvas,"plans":plans,"skipped":skipped,"reasons":reasons}

    def remember_resize(self,snapshot):
        # If another style is selected before the move completes, retain the
        # preferred centre for the next change rather than adopting the interim size.
        for p in snapshot["plans"]:
            t=p["old"]
            self.memory[p["key"]]={"preferred":p["preferred"],"canvas":snapshot["canvas"],"signature":transform_key(t,p["newSize"]),"position":(t["positionX"],t["positionY"])}

    def apply(self,client,snapshot,still_current=lambda:True):
        moved=0;skipped=snapshot["skipped"];oversize=0
        if not snapshot["plans"]:return moved,skipped,oversize
        if not still_current():return 0,skipped+len(snapshot["plans"]),0
        if client.request("GetSceneCollectionList").get("currentSceneCollectionName")!=snapshot["collection"]:
            return 0,skipped+len(snapshot["plans"]),0
        video=client.request("GetVideoSettings")
        if (video["baseWidth"],video["baseHeight"])!=snapshot["canvas"]:
            return 0,skipped+len(snapshot["plans"]),0
        # Revalidate identity and lock in each scene before modifying position.
        rows={}
        for p in snapshot["plans"]:
            ref=p["ref"];name=p["sceneId"]
            if not still_current():skipped+=1;continue
            if name not in rows:
                rows[name]=client.request("GetGroupSceneItemList" if p.get("group") else "GetSceneItemList",p["sceneRef"]).get("sceneItems",[])
            item=next((i for i in rows[name] if i.get("sceneItemId")==ref["sceneItemId"]),None)
            if not item or bool(item.get("sceneItemLocked"))!=p.get("locked",False) or item.get("sourceName")!=p["source"] or (p["sourceUuid"] and item.get("sourceUuid")!=p["sourceUuid"]):
                skipped+=1;continue
            t=client.request("GetSceneItemTransform",ref)["sceneItemTransform"]
            try:
                # A manual move, rotation or scaling while switching wins.
                if transform_key(t,p["oldSize"])!=transform_key(p["old"],p["oldSize"]) or (not p.get("group") and not same_position(t,(p["old"]["positionX"],p["old"]["positionY"]))):
                    skipped+=1;continue
                ratio=p.get("ratio",1)
                scaled={**t,"scaleX":t["scaleX"]*ratio,"scaleY":t["scaleY"]*ratio}
                position,too_big=target_position(scaled,p["newSize"],p["preferred"],snapshot["canvas"]) if p.get("keep",True) else ((t["positionX"],t["positionY"]),False)
            except (ValueError,KeyError,TypeError):
                skipped+=1;continue
            if not still_current():skipped+=1;continue
            if ratio!=1 or not same_position(t,position,.01):
                if client.request("GetSceneCollectionList").get("currentSceneCollectionName")!=snapshot["collection"]:
                    skipped+=1;continue
                if not still_current():skipped+=1;continue
                change={"positionX":position[0],"positionY":position[1]} if p.get("keep",True) else {}
                if ratio!=1:change.update(scaleX=scaled["scaleX"],scaleY=scaled["scaleY"])
                client.request("SetSceneItemTransform",{**ref,"sceneItemTransform":change})
                t=client.request("GetSceneItemTransform",ref)["sceneItemTransform"]
                moved+=1
                if ratio!=1 and (abs(t["scaleX"]-scaled["scaleX"])>1e-5 or abs(t["scaleY"]-scaled["scaleY"])>1e-5):
                    skipped+=1
            if too_big:oversize+=1
            # Record actual OBS position (OBS may quantise to half-pixels).
            self.memory[p["key"]]={"preferred":p["preferred"],"canvas":snapshot["canvas"],"signature":transform_key(t,p["newSize"]),"position":(t["positionX"],t["positionY"])}
        # Bound memory during long sessions with many scene collection changes.
        while len(self.memory)>2000:self.memory.pop(next(iter(self.memory)))
        return moved,skipped,oversize
