"""Native Save As helper. Returns a path and explicit replacement consent."""
import sys, json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

def choose(root, folder, suggestion):
    folder=Path(folder).resolve()
    while True:
        path=filedialog.asksaveasfilename(parent=root,title="Save custom overlay style",
            initialdir=str(folder),initialfile=suggestion+".json",
            defaultextension=".json",filetypes=[("Overlay style","*.json")],
            confirmoverwrite=False)
        if not path: return None
        p=Path(path)
        if p.parent.resolve()!=folder or p.suffix.lower()!=".json":
            messagebox.showerror("Invalid location","Save inside the styles/custom folder as a JSON file.",parent=root)
            continue
        existing=next((f for f in folder.iterdir() if f.name.casefold()==p.name.casefold()),None)
        if existing is not None:
            if existing.is_symlink() or not existing.is_file():
                messagebox.showerror("Invalid style file","Choose a different filename.",parent=root)
                continue
            if not messagebox.askyesno("Replace custom style?",
                f'A custom style named "{existing.stem}" already exists. Replace it with your edits?',
                parent=root,default=messagebox.NO):
                suggestion=p.stem
                continue
            return {"path":str(existing),"replace":True}
        return {"path":str(p),"replace":False}

def main():
    root=tk.Tk()
    root.withdraw()
    root.attributes("-topmost",True)
    try:
        print(json.dumps(choose(root,sys.argv[1],sys.argv[2])),flush=True)
    finally:
        root.destroy()
if __name__=="__main__":main()
