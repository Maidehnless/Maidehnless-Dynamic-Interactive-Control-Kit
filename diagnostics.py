"""Bounded, local diagnostics. Do not log tokens, song queries or viewer names."""
import logging
from logging.handlers import RotatingFileHandler
import time

log=logging.getLogger("dick")

def configure(folder,filename="bridge.log"):
    logger=log if filename=="bridge.log" else logging.getLogger("dick.restart")
    logger.propagate=False
    if not logger.handlers:
        handler=RotatingFileHandler(folder/filename,maxBytes=1024*1024,backupCount=3,encoding="utf-8")
        fmt=logging.Formatter("%(asctime)sZ %(levelname)s %(message)s",datefmt="%Y-%m-%dT%H:%M:%S")
        fmt.converter=time.gmtime
        handler.setFormatter(fmt)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger

def request_id(value):
    import re
    return value if isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}",value) else "invalid"

def failure(exc):
    # Exception strings can contain a URL, query or credential. Log type and numeric error only.
    return type(exc).__name__ + (" errno="+str(exc.errno) if isinstance(getattr(exc,"errno",None),int) else "")
