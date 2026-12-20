"""Install a single extension without replacing other Spicetify extensions."""
import os
from pathlib import Path
import shutil
import subprocess

FILENAME="introvert-cafe-bridge.js"
def cli_path():
    exe=shutil.which("spicetify") or shutil.which("spicetify.exe")
    if exe: return exe
    for root in (os.environ.get("LOCALAPPDATA"),os.environ.get("APPDATA")):
        if root:
            p=Path(root)/"spicetify"/"spicetify.exe"
            if p.is_file(): return str(p)
    raise RuntimeError("Spicetify executable not found. Open PowerShell and check 'spicetify -v'.")

def install(base, token, log, remove=False):
    exe=cli_path()
    root=Path(os.environ["APPDATA"])/"spicetify"/"Extensions"
    root.mkdir(parents=True,exist_ok=True)
    dest=root/FILENAME
    if not remove:
        js=(base/FILENAME).read_text(encoding="utf-8")
        dest.write_text(js.replace("__INTROVERT_CAFE_PAIRING_KEY__",token),encoding="utf-8")
        log("Extension copied to "+str(dest))
    commands=[["config","extensions",FILENAME+("-" if remove else "")],["apply"]]
    for args in commands:
        log("spicetify "+" ".join(args))
        result=subprocess.run([exe,*args],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              text=True,errors="replace",timeout=120,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        log(result.stdout.strip())
        if result.returncode: raise RuntimeError("Spicetify command failed; see installation log.")
    if remove: dest.unlink(missing_ok=True)
