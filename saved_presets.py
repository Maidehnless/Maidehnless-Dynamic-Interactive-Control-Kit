"""Separate saved preset files; built-in templates are never written."""
import json,re,uuid,datetime
from pathlib import Path
import design
def create(folder,name,value):
    if not isinstance(name,str) or not name.strip() or len(name.strip())>100: raise ValueError("Choose a name (1–100 characters)")
    clean=design.validate(value)
    if clean["mode"]!="preset": raise ValueError("Expected a template design")
    clean["presetName"]=name.strip()
    folder.mkdir(parents=True,exist_ok=True)
    id=uuid.uuid4().hex
    rec={"id":id,"name":name.strip(),"created":datetime.datetime.now(datetime.timezone.utc).isoformat(),"design":clean}
    path=folder/(id+".json")
    with path.open("x",encoding="utf-8") as f: json.dump(rec,f,indent=2,ensure_ascii=False)
    return rec
def read(folder,id):
    if not re.fullmatch("[a-f0-9]{32}",id): raise ValueError("Invalid saved design ID")
    rec=json.loads((folder/(id+".json")).read_text(encoding="utf-8"))
    if rec.get("id")!=id: raise ValueError("Invalid saved file")
    rec["design"]=design.validate(rec["design"])
    return rec
def listing(folder):
    out=[]
    for p in folder.glob("*.json"):
        try:
            r=read(folder,p.stem)
            out.append({k:r[k] for k in ("id","name","created")}|{"width":r["design"]["width"],"height":r["design"]["height"],"preset":r["design"]["preset"]["id"]})
        except (OSError,ValueError,KeyError,TypeError): continue
    return sorted(out,key=lambda r:r["created"],reverse=True)
