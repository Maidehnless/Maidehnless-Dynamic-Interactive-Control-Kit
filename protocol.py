"""Opt-in, per-user Windows URL handler. Only two fixed actions; no shell or arbitrary commands."""
import os,sys
from pathlib import Path
KEY=r"Software\Classes\dick"
def parse(uri):
    if uri in ("dick://start","dick://start/"):return False
    if uri in ("dick://start-obs","dick://start-obs/"):return True
    raise ValueError("Unsupported D.I.C.K URL")
def command(base):
    executable=base/".venv"/"Scripts"/"pythonw.exe"
    return f'"{executable}" "{base/"app.pyw"}" --protocol "%1"'
def configure(base,remove=False):
    if os.name!="nt":return
    import winreg
    expected=command(base)
    if remove:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY+r"\shell\open\command") as k:
                if winreg.QueryValue(k,None)!=expected:return
        except FileNotFoundError:return
        for suffix in (r"\shell\open\command",r"\shell\open",r"\shell",""):
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER,KEY+suffix)
        return
    # Do not silently hijack an unrelated existing URL scheme.
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY) as k:
            if winreg.QueryValue(k,None)!="URL:D.I.C.K bridge":raise ValueError("The dick: URL scheme belongs to another application.")
    except FileNotFoundError:pass
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,KEY) as k:
        winreg.SetValueEx(k,"",0,winreg.REG_SZ,"URL:D.I.C.K bridge")
        winreg.SetValueEx(k,"URL Protocol",0,winreg.REG_SZ,"")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,KEY+r"\shell\open\command") as k:
        winreg.SetValueEx(k,"",0,winreg.REG_SZ,expected)
