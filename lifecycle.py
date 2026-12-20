"""Only the running bridge checks processes; no resident watcher or startup service."""
import time
import os

def running_names():
    if os.name!="nt": return None
    # Native Windows process snapshot: no repeated tasklist subprocesses.
    import ctypes as ct
    from ctypes import wintypes as wt
    class Entry(ct.Structure):
        _fields_=[("dwSize",wt.DWORD),("cntUsage",wt.DWORD),("th32ProcessID",wt.DWORD),
                  ("th32DefaultHeapID",ct.c_size_t),("th32ModuleID",wt.DWORD),("cntThreads",wt.DWORD),
                  ("th32ParentProcessID",wt.DWORD),("pcPriClassBase",wt.LONG),("dwFlags",wt.DWORD),
                  ("szExeFile",wt.WCHAR*260)]
    k=ct.WinDLL("kernel32",use_last_error=True)
    k.CreateToolhelp32Snapshot.argtypes=[wt.DWORD,wt.DWORD];k.CreateToolhelp32Snapshot.restype=wt.HANDLE
    for f in (k.Process32FirstW,k.Process32NextW):
        f.argtypes=[wt.HANDLE,ct.POINTER(Entry)];f.restype=wt.BOOL
    k.CloseHandle.argtypes=[wt.HANDLE];k.CloseHandle.restype=wt.BOOL
    h=k.CreateToolhelp32Snapshot(2,0)
    if h is None or h==ct.c_void_p(-1).value: return None
    try:
        e=Entry();e.dwSize=ct.sizeof(Entry)
        if not k.Process32FirstW(h,ct.byref(e)): return None
        names=set()
        while True:
            name=e.szExeFile.lower()
            if name in ("spotify.exe","obs64.exe","obs32.exe"): names.add(name)
            if not k.Process32NextW(h,ct.byref(e)): break
        return names
    finally:k.CloseHandle(h)

def watch(stop,require_obs=False,scan=running_names,interval=5,initial_grace=45,exit_grace=15):
    started=time.monotonic(); was_running=False; absent_since=None
    while not stop.is_set():
        names=scan(); now=time.monotonic()
        if names is not None:
            present="spotify.exe" in names and (not require_obs or bool({"obs64.exe","obs32.exe"} & names))
            if present: was_running=True; absent_since=None
            else:
                if absent_since is None: absent_since=now
                if (not was_running and now-started>=initial_grace) or (was_running and now-absent_since>=exit_grace):
                    stop.set(); return
        stop.wait(interval)
