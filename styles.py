"""Portable style files. The bundled template directory is read-only to the app."""
import json, re, sys, subprocess, os, tempfile
from pathlib import Path
import design, presets, settings

def valid_name(name):
    if (not isinstance(name,str) or not 1<=len(name)<=100 or name!=name.strip()
        or name.endswith(".") or re.search(r'[<>:"/\\|?*\x00-\x1f]',name)
        or name in (".","..") or name.split(".")[0].upper() in
        {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}):
        raise ValueError("Choose a valid Windows filename (1–100 characters).")
    return name

def template(root,id):
    if id not in presets.BY_ID: raise ValueError("Unknown template")
    t=json.loads((root/"templates"/(id+".json")).read_text(encoding="utf-8"))
    if t!=presets.BY_ID[id]: raise ValueError("Bundled template has been modified; restore the original file.")
    d=design.default(settings.DEFAULT)
    return design.validate({**d,"mode":"preset","preset":t["values"],"presetName":t["name"],"styleId":"template:"+id})

def read(root,id):
    if not isinstance(id,str): raise ValueError("Invalid style")
    if id.startswith("template:"): return template(root,id.split(":",1)[1])
    if not id.startswith("custom:"): raise ValueError("Unknown style")
    name=valid_name(id.split(":",1)[1]); p=root/"custom"/(name+".json")
    if p.is_symlink() or p.stat().st_size>800000: raise ValueError("Invalid style file")
    raw=json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(raw,dict): raise ValueError("Invalid custom style")
    return design.validate({**raw.get("design",raw),"presetName":name,"styleId":"custom:"+name})

def listing(root):
    out={"templates":[],"custom":[]}
    for t in presets.CATALOG:
        d=template(root,t["id"])
        out["templates"].append(dict(id=d["styleId"],name=t["name"],mode=d["mode"],width=d["width"],height=d["height"]))
    for p in sorted((root/"custom").glob("*.json"),key=lambda x:x.stem.casefold()):
        try:
            d=read(root,"custom:"+p.stem)
            out["custom"].append(dict(id=d["styleId"],name=p.stem,mode=d["mode"],width=d["width"],height=d["height"]))
        except (OSError,ValueError,TypeError,KeyError,AttributeError): continue
    return out

def write(root,name,value,replace=False):
    name=valid_name(name); folder=root/"custom"; folder.mkdir(parents=True,exist_ok=True)
    if folder.is_symlink(): raise ValueError("Custom style folder must not be a symbolic link")
    matches=[p for p in folder.iterdir() if p.name.casefold()==(name+".json").casefold()]
    if len(matches)>1: raise ValueError("Multiple styles have that name; choose another filename.")
    if matches:
        if not replace: raise ValueError("A style with that name already exists. Confirm replacement or choose another filename.")
        p=matches[0]
        if p.is_symlink() or not p.is_file(): raise ValueError("Invalid style file")
        name=p.stem
    else:
        p=folder/(name+".json")
    d=design.validate({**value,"presetName":name,"styleId":"custom:"+name})
    # Fully serialise before changing the existing file.
    payload=json.dumps(d,indent=2,ensure_ascii=False)
    if matches:
        tmp=None
        try:
            with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=folder,suffix=".tmp",delete=False) as f:
                tmp=Path(f.name);f.write(payload);f.flush();os.fsync(f.fileno())
            os.replace(tmp,p)
        finally:
            if tmp is not None and tmp.exists(): tmp.unlink()
    else:
        with p.open("x",encoding="utf-8") as f:f.write(payload)
    return d

def initial_name(name):
    name=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',str(name)).strip().rstrip(".")[:85] or "My overlay"
    try: valid_name(name)
    except ValueError: name="My overlay"
    return name

def suggest_name(root,name):
    name=initial_name(name)
    used={p.stem.casefold() for p in (root/"custom").glob("*.json")}
    base=name; n=2
    while name.casefold() in used: name=f"{base} ({n})"; n+=1
    return name

def choose_file(root,suggestion):
    folder=root/"custom"; folder.mkdir(parents=True,exist_ok=True)
    # Separate process: Tk's native Windows dialog does not block bridge playback.
    r=subprocess.run([sys.executable,str(Path(__file__).with_name("save_dialog.py")),str(folder),initial_name(suggestion)],
                     capture_output=True,text=True,encoding="utf-8",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if r.returncode: raise ValueError("Windows Save As could not open: "+r.stderr.strip()[:300])
    result=json.loads(r.stdout)
    if result is None: return None
    if not isinstance(result,dict) or type(result.get("replace")) is not bool: raise ValueError("Invalid Save As response")
    p=Path(result["path"])
    if p.parent.resolve()!=folder.resolve() or p.suffix.lower()!=".json":
        raise ValueError("Save the style as a JSON file inside the styles/custom folder.")
    return valid_name(p.stem),result["replace"]

def migrate(root,legacy_folder,active):
    """Copy old files once; never remove originals. Keep existing active layout."""
    folder=root/"custom"; folder.mkdir(parents=True,exist_ok=True)
    marker=root/".migration-v051"
    if marker.exists(): return active
    matched=None
    for p in sorted(legacy_folder.glob("*.json")):
        try:
            r=json.loads(p.read_text(encoding="utf-8")); d=design.validate(r["design"])
            name=suggest_name(root,r["name"]); saved=write(root,name,d)
            if active and d==active: matched=saved
        except (OSError,ValueError,TypeError,KeyError,AttributeError): continue
    if active and not active.get("styleId"):
        active=matched or write(root,suggest_name(root,active.get("presetName") or "Previous overlay"),active)
    marker.touch()
    return active
