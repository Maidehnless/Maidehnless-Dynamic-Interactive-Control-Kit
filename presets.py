"""Immutable built-in catalog and validated instance settings."""
import json, re, math
from pathlib import Path
CATALOG=json.loads((Path(__file__).resolve().parent/"overlay"/"catalog.json").read_text(encoding="utf-8"))
BY_ID={p["id"]:p for p in CATALOG}
RANGES={"width":(40,2560),"padding":(0,80),"gap":(0,80),"lineGap":(0,30),"artSize":(16,500),"artRadius":(0,250),"radius":(0,500),"borderWidth":(0,16),"opacity":(0,100),"angle":(0,360),"titleSize":(8,100),"artistSize":(8,100),"albumSize":(8,80),"labelSize":(8,50),"weight":(100,900),"speed":(5,400),"transitionDuration":(100,2000),"spinSpeed":(1,60)}
COLORS=("bgA","bgB","borderColor","artBackground","titleColor","artistColor","albumColor","labelColor","accent")
BOOLS=("showArt","showTitle","showArtists","showAlbum","showLabel","collapseArt","spinArt","spinHole")
def validate(value):
    if not isinstance(value,dict): raise ValueError("Invalid template settings")
    id=value.get("id","espresso")
    if not isinstance(id,str) or id not in BY_ID: raise ValueError("Unknown template")
    p=BY_ID[id]["values"].copy()
    for k,(a,b) in RANGES.items():
        v=value.get(k,p[k])
        if type(v) is not int or not a<=v<=b: raise ValueError(f"{k}: expected {a}–{b}")
        p[k]=v
    for k in COLORS:
        v=value.get(k,p[k])
        if not isinstance(v,str) or not re.fullmatch("#[0-9a-fA-F]{6}",v): raise ValueError(k+": invalid colour")
        p[k]=v
    for k in BOOLS:
        v=value.get(k,p[k])
        if type(v) is not bool: raise ValueError(k+": expected boolean")
        p[k]=v
    for k,limit in (("font",100),("label",80)):
        v=value.get(k,p[k])
        if not isinstance(v,str) or len(v)>limit or (k=="font" and not v.strip()): raise ValueError(k+": invalid text")
        p[k]=v
    v=value.get("overflow",p["overflow"])
    if v not in ("shrink","clip","marquee"): raise ValueError("Invalid overflow mode")
    p["overflow"]=v
    for k in ("transitionIn","transitionOut","transitionChange"):
        v=value.get(k,"none")
        if v not in ("none","fade","blur","glitch","slide","zoom","pixelate"): raise ValueError("Invalid transition")
        p[k]=v
    direction=value.get("spinDirection",p["spinDirection"])
    if direction not in ("clockwise","counterclockwise"): raise ValueError("Invalid rotation direction")
    p["spinDirection"]=direction
    if "spinArt" not in value: p["spinArt"]=False
    return p
def metrics(p):
    layout=BY_ID[p["id"]]["layout"]
    active=[p[size] for show,size in (("showLabel","labelSize"),("showTitle","titleSize"),("showArtists","artistSize"),("showAlbum","albumSize")) if p[show]]
    th=sum(math.ceil(n*1.22) for n in active)+max(0,len(active)-1)*p["lineGap"]
    inset=2*(p["padding"]+p["borderWidth"])
    art=p["artSize"] if p["showArt"] else 0
    gap=p["gap"] if art and active else 0
    if layout=="stack":
        w=max(40,p["width"],inset+max(art,40 if active else 0))
        h=max(32,inset+art+gap+th)
    else:
        # The entered width is the preferred full banner width; hiding artwork
        # optionally removes exactly its footprint without losing text space.
        target=p["width"]-(p["artSize"]+p["gap"] if not art and active and p["collapseArt"] else 0)
        w=max(40,inset+art+gap+(40 if active else 0),target if active else 0)
        h=max(32,inset+max(art,th))
    return {"width":min(2560,w),"height":min(1440,h)}
