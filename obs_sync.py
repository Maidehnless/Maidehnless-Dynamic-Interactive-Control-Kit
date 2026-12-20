"""Local OBS WebSocket v5 client. Syncs overlay dimensions and safe scene-item positions."""
import base64, hashlib, json, threading, time, uuid, os
from pathlib import Path
from urllib.parse import urlsplit
from websockets.sync.client import connect
from obs_placement import PlacementManager

DEFAULT={"enabled":False,"port":4455,"source":"","password":"","keepPosition":True,"quality":1}
POLL_SECONDS=4
class OBSFailure(Exception): pass

def _dpapi(data, decrypt=False):
    # Current Windows user protection; no credentials in the public overlay or logs.
    if os.name != "nt": raise OSError("Password persistence requires Windows.")
    import ctypes
    from ctypes import wintypes
    class BLOB(ctypes.Structure):
        _fields_=[("cbData",wintypes.DWORD),("pbData",ctypes.POINTER(ctypes.c_ubyte))]
    buf=(ctypes.c_ubyte*len(data)).from_buffer_copy(data)
    src=BLOB(len(data),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte))); dst=BLOB()
    crypt=ctypes.windll.crypt32; kernel=ctypes.windll.kernel32
    # CRYPTPROTECT_UI_FORBIDDEN: no unexpected system prompts.
    func=crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    func.argtypes=[ctypes.POINTER(BLOB),ctypes.c_void_p,ctypes.POINTER(BLOB),ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(BLOB)]
    func.restype=wintypes.BOOL
    kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p
    if not func(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst)):
        raise OSError("Windows could not protect or unlock the OBS password.")
    try: return ctypes.string_at(dst.pbData,dst.cbData)
    finally: kernel.LocalFree(ctypes.cast(dst.pbData,ctypes.c_void_p))

def seal(password):
    return base64.b64encode(_dpapi(password.encode("utf-8"))).decode("ascii") if password else ""
def unseal(value):
    return _dpapi(base64.b64decode(value,validate=True),True).decode("utf-8") if value else ""

def validate(raw,previous=None):
    if not isinstance(raw,dict): raise ValueError("Invalid OBS settings.")
    old=previous or DEFAULT
    out={k:raw.get(k,old[k]) for k in ("enabled","port","source","keepPosition","quality")}
    if type(out["quality"]) is not int or not 1<=out["quality"]<=4:raise ValueError("Render quality must be 1–4.")
    if type(out["keepPosition"]) is not bool:raise ValueError("Invalid position setting.")
    if type(out["enabled"]) is not bool: raise ValueError("Invalid sync setting.")
    if type(out["port"]) is not int or not 1<=out["port"]<=65535: raise ValueError("Port must be 1–65535.")
    if not isinstance(out["source"],str) or len(out["source"])>500: raise ValueError("Invalid browser source.")
    password=raw.get("password","")
    if not isinstance(password,str) or len(password)>500: raise ValueError("Invalid OBS password.")
    if type(raw.get("clearPassword",False)) is not bool: raise ValueError("Invalid password setting.")
    out["password"]=password or ("" if raw.get("clearPassword") else old["password"])
    return out

def load(path):
    try:
        raw=json.loads(path.read_text(encoding="utf-8"))
        cfg=validate(raw)
        # Ignore any plain-text password property in the file.
        cfg["password"]=""
        try: cfg["password"]=unseal(raw.get("protectedPassword",""))
        except (OSError,ValueError,TypeError): return cfg, "Saved password could not be unlocked. Re-enter it in Spotify."
        return cfg,""
    except (OSError,ValueError,TypeError): return {**DEFAULT,"quality":2},"" if not path.exists() else "Invalid OBS settings reset."

def save(path,cfg):
    raw={k:cfg[k] for k in ("enabled","port","source","keepPosition","quality")}
    raw["protectedPassword"]=seal(cfg["password"])
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(raw,indent=2),encoding="utf-8");tmp.replace(path)

def matching_url(raw):
    try:
        u=urlsplit(raw)
        return (u.scheme=="http" and u.hostname=="127.0.0.1" and u.port==8787
                and not u.username and not u.password and u.path in ("/overlay","/") and u.query in ("","density=2","density=3","density=4") and not u.fragment)
    except (ValueError,TypeError,AttributeError): return False

def density(url):
    q=urlsplit(url).query
    return int(q[-1]) if q in ("density=2","density=3","density=4") else 1

def auth_response(password,salt,challenge):
    secret=base64.b64encode(hashlib.sha256((password+salt).encode()).digest()).decode()
    return base64.b64encode(hashlib.sha256((secret+challenge).encode()).digest()).decode()

class Client:
    def __init__(self,port,password):
        self.ws=connect(f"ws://127.0.0.1:{port}",open_timeout=2,close_timeout=1,
                        ping_interval=20,ping_timeout=10,proxy=None,max_size=4*1024*1024)
        try:
            hello=self.recv()
            if hello.get("op")!=0 or hello.get("d",{}).get("rpcVersion",0)<1:
                raise OBSFailure("Expected OBS WebSocket v5.")
            auth=hello["d"].get("authentication")
            identify={"rpcVersion":1,"eventSubscriptions":0}
            if auth:
                if not password: raise OBSFailure("OBS requires a password. Enter it in Spotify.")
                identify["authentication"]=auth_response(password,auth["salt"],auth["challenge"])
            self.send(1,identify)
            if self.recv().get("op")!=2: raise OBSFailure("OBS did not accept the connection.")
        except Exception:
            self.close();raise
    def send(self,op,data): self.ws.send(json.dumps({"op":op,"d":data}))
    def recv(self,timeout=3): return json.loads(self.ws.recv(timeout=timeout))
    def request(self,kind,data=None):
        reqid=uuid.uuid4().hex
        self.send(6,{"requestType":kind,"requestId":reqid,"requestData":data or {}})
        end=time.monotonic()+3
        while True:
            msg=self.recv(max(.01,end-time.monotonic()));d=msg.get("d",{})
            if msg.get("op")==7 and d.get("requestId")==reqid:
                status=d.get("requestStatus",{})
                if not status.get("result"): raise OBSFailure(f"{kind} rejected by OBS (code {status.get('code','?')}).")
                return d.get("responseData",{})
            if time.monotonic()>=end: raise OBSFailure("OBS request timed out.")
    def close(self):
        try:self.ws.close()
        except Exception:pass

def sync_once(client,cfg,width,height,still_current=lambda:True,placement=None):
    """Resize matching inputs and optionally reposition eligible scene items."""
    moved=skipped=oversize=0;placement_warning=False;no_direct=False;resized=False;quality_skipped=False;quality_reasons=[]
    if placement is None:placement=PlacementManager()
    sources=[]
    for row in client.request("GetInputList",{"inputKind":"browser_source"}).get("inputs",[]):
        if row.get("inputKind")!="browser_source":continue
        name=row.get("inputName")
        if not isinstance(name,str):continue
        try:
            info=client.request("GetInputSettings",{"inputName":name})
        except OBSFailure:
            continue  # Input may have been removed since GetInputList.
        s=info.get("inputSettings",{})
        if info.get("inputKind")=="browser_source" and not s.get("is_local_file",False) and matching_url(s.get("url","")):
            sources.append({"name":name,"width":s.get("width",800),"height":s.get("height",600),"density":density(s.get("url",""))})
    targets=[s for s in sources if not cfg["source"] or s["name"]==cfg["source"]]
    if not targets:return sources,False,"No matching overlay source found." if not cfg["source"] else "Selected source not found or URL changed."
    for s in targets:
        old_density=s["density"]
        desired_density=max(1,min(cfg.get("quality",1),4096//max(width,height)))
        factor=desired_density
        target=(width*factor,height*factor)
        if not still_current():return sources,False,"New banner or settings pending."
        if (s["width"],s["height"])!=target or old_density!=factor:
            # Recheck URL before applying: OBS could have changed collections/inputs.
            info=client.request("GetInputSettings",{"inputName":s["name"]})
            current=info.get("inputSettings",{})
            if info.get("inputKind")!="browser_source" or current.get("is_local_file",False) or not matching_url(current.get("url","")):
                return sources,False,"Source changed; retrying."
            old_size=(current.get("width",800),current.get("height",600))
            old_density=density(current["url"])
            if old_size==target and old_density==factor:
                s["width"],s["height"]=old_size
                continue
            snapshot=None
            if old_density!=factor:
                try:
                    snapshot=placement.capture(client,s["name"],old_size,target,old_density/factor,cfg.get("keepPosition",True))
                    if snapshot["skipped"] or not snapshot["plans"]:raise ValueError(", ".join(set(snapshot.get("reasons",[]))) or "No scene items found")
                except (OBSFailure,ValueError,KeyError,TypeError) as e:
                    quality_reasons.append(str(e) if isinstance(e,(OBSFailure,ValueError)) else "Invalid OBS transform");quality_skipped=True;factor=old_density;target=(width*factor,height*factor);snapshot=None
                    if max(target)>4096:return sources,False,"Quality change blocked by unsupported scene item; reduce banner size or remove unsupported crop/bounds."
            if old_size==target and old_density==factor:continue
            if snapshot is None and cfg.get("keepPosition",True) and placement:
                try:
                    snapshot=placement.capture(client,s["name"],old_size,target)
                except (OBSFailure,ValueError,KeyError,TypeError):
                    # Dimension sync is independent of the placement feature.
                    placement_warning=True
            if not still_current():return sources,False,"New banner or settings pending."
            # Placement capture can involve several scenes; recheck the input
            # immediately before writing, since its name may have been reused.
            if snapshot:
                verify=client.request("GetInputSettings",{"inputName":s["name"]})
                v=verify.get("inputSettings",{})
                if verify.get("inputKind")!="browser_source" or v.get("is_local_file",False) or not matching_url(v.get("url","")) or (v.get("width",800),v.get("height",600))!=old_size or density(v.get("url",""))!=old_density:
                    return sources,False,"Source changed during position check; retrying."
            if not still_current():return sources,False,"New banner or settings pending."
            if factor!=old_density and snapshot and client.request("GetSceneCollectionList").get("currentSceneCollectionName")!=snapshot["collection"]:
                return sources,False,"Scene collection changed; retrying."
            resized=True
            new_settings={"width":target[0],"height":target[1]}
            if factor!=old_density:new_settings["url"]="http://127.0.0.1:8787/overlay"+("?density="+str(factor) if factor>1 else "")
            client.request("SetInputSettings",{"inputName":s["name"],"inputSettings":new_settings,"overlay":True})
            updated=client.request("GetInputSettings",{"inputName":s["name"]}).get("inputSettings",{})
            s["width"],s["height"]=updated.get("width",800),updated.get("height",600)
            s["density"]=density(updated.get("url",current["url"]))
            if snapshot and (s["width"],s["height"])==target:

                try:
                    placement.remember_resize(snapshot)
                    # Once physical density changes, compensate scale even if a new
                    # style is queued meanwhile; the next pass handles that style.
                    m,k,o=placement.apply(client,snapshot,(lambda:True) if factor!=old_density else still_current)
                    moved+=m;skipped+=k;oversize+=o
                    if factor!=old_density:
                        if k:placement_warning=True;placement.quality_faults[s["name"]]="Scale compensation not confirmed; inspect OBS Edit Transform"
                        else:placement.quality_faults.pop(s["name"],None)
                    if not snapshot["plans"] and not snapshot["skipped"]:no_direct=True
                except (OBSFailure,ValueError,KeyError,TypeError):
                    placement_warning=True
                    if factor!=old_density:placement.quality_faults[s["name"]]="Scale compensation failed; inspect OBS Edit Transform"
    faults=[placement.quality_faults[s["name"]] for s in targets if s["name"] in placement.quality_faults]
    if faults:quality_skipped=True;quality_reasons.extend(faults)
    synced=not quality_skipped and all((s["width"],s["height"],s["density"])==(width*desired_density,height*desired_density,desired_density) for s in targets)
    message=("Synchronised" if synced else "Waiting for OBS dimensions")+f" · {len(targets)} source"+("s" if len(targets)!=1 else "")
    notes=""
    if moved:notes+=f" · {moved} placement"+("s" if moved!=1 else "")+" adjusted"
    if skipped:notes+=f" · {skipped} placement"+("s" if skipped!=1 else "")+" skipped (locked, custom transform or changed)"
    if oversize:notes+=" · Oversized banner centred on overflowing axis"
    if no_direct:notes+=" · No direct scene items found"
    if placement_warning:notes+=" · Position check unavailable"
    if placement and cfg.get("keepPosition",True):
        if resized:placement.last_message=notes
        message+=placement.last_message
    if quality_skipped:message="Quality not applied completely · "+("; ".join(dict.fromkeys(quality_reasons)) or "Check source transform")
    return sources,synced,message

class Synchroniser:
    def __init__(self,path,dimensions,stop):
        self.path=path;self.dimensions=dimensions;self.stop=stop;self.wake=threading.Event()
        self.lock=threading.RLock();self.cfg,warning=load(path)
        self.status={"state":"waiting" if self.cfg["enabled"] else "disabled","message":warning or ("Waiting for OBS" if self.cfg["enabled"] else "Automatic sync disabled"),"sources":[],"synced":False}
    def config(self,raw):
        with self.lock:
            new=validate(raw,self.cfg)
            save(self.path,new);self.cfg=new
            self.status={"state":"waiting" if new["enabled"] else "disabled","message":"Connecting to OBS…" if new["enabled"] else "Automatic sync disabled","sources":[],"synced":False}
        self.wake.set()
        return self.snapshot()
    def notify(self):self.wake.set()
    def snapshot(self):
        w,h=self.dimensions()
        with self.lock:
            state=dict(self.status)
            if state.get("desired")!=[w,h]:state["synced"]=False
            return {**state,"desired":[w,h],"config":{k:self.cfg[k] for k in ("enabled","port","source","keepPosition","quality")},"hasPassword":bool(self.cfg["password"])}
    def publish(self,cfg,**status):
        with self.lock:
            if cfg==self.cfg:self.status=status
    def run(self,client_factory=Client):
        client=None;connected_key=None;placement=PlacementManager();last_placement=None
        try:
            while not self.stop.is_set():
                self.wake.clear()
                with self.lock:cfg=self.cfg.copy()
                key=(cfg["port"],cfg["password"])
                if last_placement!=(cfg["enabled"],cfg["keepPosition"],cfg["source"],key):
                    placement.clear();last_placement=(cfg["enabled"],cfg["keepPosition"],cfg["source"],key)
                if client and (not cfg["enabled"] or key!=connected_key):
                    client.close();client=None;placement.clear()
                delay=POLL_SECONDS
                if not cfg["enabled"]:
                    self.publish(cfg,state="disabled",message="Automatic sync disabled",sources=[],synced=False)
                else:
                    try:
                        if not client:
                            client=client_factory(*key);connected_key=key
                        w,h=self.dimensions()
                        def current():
                            with self.lock: same=self.cfg==cfg
                            return same and not self.stop.is_set() and self.dimensions()==(w,h)
                        sources,synced,message=sync_once(client,cfg,w,h,current,placement)
                        self.publish(cfg,state="connected",message=message,sources=sources,synced=synced,desired=[w,h])
                    except Exception as e:
                        if client:client.close();client=None;placement.clear()
                        # Never echo arbitrary websocket errors or authentication data.
                        message=str(e) if isinstance(e,OBSFailure) else "OBS unavailable or authentication failed. Check the server and password."
                        if getattr(getattr(e,"rcvd",None),"code",None)==4009:message="OBS password is incorrect."
                        self.publish(cfg,state="waiting",message=message,sources=[],synced=False)
                        delay=5
                self.wake.wait(delay)
        finally:
            if client:client.close()
