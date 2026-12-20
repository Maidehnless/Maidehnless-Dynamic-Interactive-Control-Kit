"""Validated local design document. No credentials or playback permissions."""
import json, re, copy, presets
TYPES=("title","artists","album","art","block","text")
HEX=re.compile(r"#[a-fA-F0-9]{6}$")
def layer(id,kind,x,y,w,h,**kw):
    d=dict(id=id,type=kind,name=kind.title(),visible=True,x=x,y=y,w=w,h=h,
           color="#FFFFFF",background="#21160E",opacity=100,radius=0,
           border=0,borderColor="#FFFFFF",font="Segoe UI",size=24,minSize=10,
           weight=600,align="left",vertical="center",overflow="shrink",speed=45,
           padding=0,fit="contain",text="",fill=100,italic=False,shadow=False)
    d.update(kw);return d

def normalize_geometry(d):
    if d["type"] in ("title","artists","album","text"):
        d["h"]=d["size"]+2*(d["padding"]+d["border"])
        d["minSize"]=min(d["minSize"],d["size"])
    if d["type"]=="art":
        d["w"]=d["h"]=min(d["w"],1440)
    return d

def default(settings):
    w,h,a=settings["width"],settings["height"],settings["art"]
    x=a+28; tw=max(20,w-x-18); title=settings["title_size"]; artist=settings["artist_size"]
    y=max(4,(h-(title+artist+30))//2)
    return validate(dict(version=1,mode="visual",width=w,height=h,layers=[
        layer("background","block",0,0,w,h,name="Background",background=settings["background"],fill=settings["opacity"],radius=12),
        layer("art","art",8,(h-a)//2,a,a,name="Album artwork",background="#543719"),
        layer("title","title",x,y,tw,title+5,name="Song title",size=title,weight=700,color=settings["accent"]),
        layer("artists","artists",x,y+title+5,tw,artist+4,name="Artist(s)",size=artist,weight=400,color=settings["secondary"]),
    ],developer=dict(html="",css="",js="")))

def validate(raw):
    if not isinstance(raw,dict) or raw.get("version")!=1: raise ValueError("Unsupported design version")
    def num(v,lo,hi,name):
        if type(v) is not int or not lo<=v<=hi: raise ValueError(f"{name}: expected {lo}–{hi}")
        return v
    def string(v,limit,name):
        if not isinstance(v,str) or len(v)>limit: raise ValueError(f"{name}: invalid text")
        return v
    def choice(v,options,name):
        if v not in options: raise ValueError(f"{name}: invalid option")
        return v
    out=dict(version=1,mode=choice(raw.get("mode"),("visual","developer","preset"),"mode"),
             width=num(raw.get("width"),40,2560,"width"),height=num(raw.get("height"),32,1440,"height"))
    legacy_preset=presets.BY_ID["espresso"]["values"].copy()
    legacy_preset["width"]=out["width"]
    out["preset"]=presets.validate(raw.get("preset",legacy_preset))
    out["presetName"]=string(raw.get("presetName",""),100,"presetName")
    out["styleId"]=string(raw.get("styleId",""),120,"styleId")
    dev_size=raw.get("developerSize",{"width":out["width"],"height":out["height"]})
    if not isinstance(dev_size,dict): raise ValueError("Invalid developer dimensions")
    out["developerSize"]={k:num(dev_size.get(k,out[k]),lo,hi,k) for k,lo,hi in (("width",40,2560),("height",32,1440))}
    if out["mode"]=="preset": out.update(presets.metrics(out["preset"]))
    elif out["mode"]=="developer": out["developerSize"]={"width":out["width"],"height":out["height"]}
    preview=raw.get("preview",{})
    if not isinstance(preview,dict): raise ValueError("Invalid screen preview")
    out["preview"]={k:num(preview.get(k,default),lo,hi,k) for k,default,lo,hi in (
        ("width",2560,40,7680),("height",1440,32,4320),("x",0,-7680,7680),("y",0,-4320,4320))}
    out["preview"]["grid"]=preview.get("grid",False)
    if type(out["preview"]["grid"]) is not bool: raise ValueError("Invalid grid setting")
    ls=raw.get("layers")
    if not isinstance(ls,list) or len(ls)>128: raise ValueError("Use up to 128 layers")
    result=[]; ids=set()
    for r in ls:
        if not isinstance(r,dict): raise ValueError("Invalid layer")
        # Migrate legacy hidden and Spotify branding layers without reviving them.
        if r.get("type")=="spotify" or r.get("visible") is False: continue
        kind=choice(r.get("type"),TYPES,"type")
        id=string(r.get("id"),64,"id")
        if not re.fullmatch(r"[A-Za-z0-9_-]+",id) or id in ids: raise ValueError("Duplicate/invalid layer ID")
        ids.add(id)
        d=layer(id,kind,0,0,100,50)
        for k,lo,hi in (("x",-2560,2560),("y",-1440,1440),("w",1,2560),("h",1,1440),("opacity",0,100),("fill",0,100),("radius",0,720),("border",0,100),("size",1,300),("minSize",1,300),("weight",100,900),("speed",5,400),("padding",0,200)):
            d[k]=num(r.get(k,d[k]),lo,hi,k)
        d["minSize"]=min(d["minSize"],d["size"])
        for k in ("visible","italic","shadow"):
            d[k]=r.get(k,d[k])
            if type(d[k]) is not bool: raise ValueError(k+": expected boolean")
        for k in ("color","background","borderColor"):
            d[k]=string(r.get(k,d[k]),7,k)
            if not HEX.fullmatch(d[k]): raise ValueError(k+": expected hex colour")
        for k,limit in (("name",100),("font",100),("text",1000)):
            d[k]=string(r.get(k,d[k]),limit,k)
        for k,opts in (("align",("left","center","right")),("vertical",("top","center","bottom")),("overflow",("shrink","clip","marquee")),("fit",("contain","cover","fill"))):
            d[k]=choice(r.get(k,d[k]),opts,k)
        result.append(normalize_geometry(d))
    out["layers"]=result
    dev=raw.get("developer",{})
    if not isinstance(dev,dict): raise ValueError("Invalid developer document")
    out["developer"]={k:string(dev.get(k,""),100000,k) for k in ("html","css","js")}
    return out

def load(path,settings):
    try: return validate(json.loads(path.read_text(encoding="utf-8")))
    except (OSError,ValueError): return default(settings)
def save(path,value):
    clean=validate(value)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(clean,indent=2,ensure_ascii=False),encoding="utf-8")
    tmp.replace(path)
    return clean
