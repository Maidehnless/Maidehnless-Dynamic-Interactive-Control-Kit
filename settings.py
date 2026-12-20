import json
import re
DEFAULT = dict(width=640,height=144,art=104,title_size=32,artist_size=24,
               background="#21160E",accent="#FFF0DB",secondary="#DFC3A0",opacity=85,
               hide_paused=True,use_fallback=False,requests_enabled=False)
LIMITS={"width":(240,1920),"height":(80,480),"art":(48,400),"title_size":(14,100),"artist_size":(12,80),"opacity":(0,100)}
def validate(raw):
    if not isinstance(raw,dict): raise ValueError("Invalid settings")
    result=DEFAULT.copy()
    for k,(lo,hi) in LIMITS.items():
        v=raw.get(k,result[k])
        if type(v) is not int or not lo<=v<=hi: raise ValueError(f"{k}: use {lo}–{hi}")
        result[k]=v
    if result["art"]>result["height"]-16: raise ValueError("Artwork must fit the height (16px padding)")
    for k in ("background","accent","secondary"):
        v=raw.get(k,result[k])
        if not isinstance(v,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",v): raise ValueError(f"{k}: invalid colour")
        result[k]=v
    for k in ("hide_paused","use_fallback","requests_enabled"):
        v=raw.get(k,result[k])
        if not isinstance(v,bool): raise ValueError(f"{k}: expected boolean")
        result[k]=v
    return result
def load(path):
    try:return validate(json.loads(path.read_text(encoding="utf-8")))
    except (OSError,ValueError):return DEFAULT.copy()
