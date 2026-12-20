"""Generate a native Streamer.bot import with references relative to the actual installation.
Does not write to Streamer.bot's files or execute any imported action.
"""
import base64
import gzip
import json
import ntpath
import os
from pathlib import Path

BASE=Path(__file__).resolve().parent
TEMPLATE=BASE/"DICK-StreamerBot-Import.txt"
def decode(text):
    raw=base64.b64decode(text.strip(),validate=True)
    if raw[:4]!=b"SBAE":raise ValueError("Unsupported import signature")
    return json.loads(gzip.decompress(raw[4:]))
def encode(doc):
    return base64.b64encode(b"SBAE"+gzip.compress(json.dumps(doc,indent=2,ensure_ascii=False).encode("utf-8"),mtime=0)).decode("ascii")

def adapt(doc,streamer_dir,framework_dir):
    def reference(name):
        if name=="Newtonsoft.Json.dll":return r".\Newtonsoft.Json.dll"
        if name not in ("System.dll","mscorlib.dll"):raise ValueError("Unexpected reference: "+name)
        target=ntpath.join(framework_dir,name)
        try:return ntpath.relpath(target,streamer_dir)
        except ValueError:return target  # separate drives
    for a in doc["data"]["actions"]:
        for sub in a["subActions"]:
            if sub.get("references"):
                sub["references"]=[reference(ntpath.basename(r)) for r in sub["references"]]
    return doc

def main():
    if os.name!="nt":raise SystemExit("This generator is intended for Windows.")
    import tkinter as tk
    from tkinter import filedialog,messagebox
    root=tk.Tk();root.withdraw()
    try:
        exe=filedialog.askopenfilename(title="Select your Streamer.bot.exe",filetypes=[("Streamer.bot executable","Streamer.bot.exe"),("Executables","*.exe")])
        if not exe:return
        if Path(exe).name.lower()!="streamer.bot.exe":raise ValueError("Choose Streamer.bot.exe.")
        sb=Path(exe).parent
        framework=Path(os.environ.get("WINDIR",r"C:\Windows"))/"Microsoft.NET"/"Framework64"/"v4.0.30319"
        for p in [framework/"mscorlib.dll",framework/"System.dll",sb/"Newtonsoft.Json.dll"]:
            if not p.is_file():raise ValueError("Required reference is missing: "+str(p))
        doc=adapt(decode(TEMPLATE.read_text(encoding="ascii")),str(sb),str(framework))
        target=filedialog.asksaveasfilename(title="Save customised Streamer.bot import",initialdir=BASE,initialfile="DICK-StreamerBot-Import-Local.txt",defaultextension=".txt",filetypes=[("Text import","*.txt")])
        if not target:return
        if Path(target).resolve()==TEMPLATE.resolve():raise ValueError("Use a new filename to keep the portable template unchanged.")
        Path(target).write_text(encode(doc),encoding="ascii")
        messagebox.showinfo("D.I.C.K","Import generated. Drag the saved text file into Streamer.bot's Import dialog.")
    except (OSError,ValueError,KeyError) as exc:
        messagebox.showerror("D.I.C.K",str(exc))
    finally:root.destroy()
if __name__=="__main__":main()
