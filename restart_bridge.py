"""Silent restart launcher, verifies shutdown and re-pairing without replaying requests."""
import json, os, subprocess, sys, time, urllib.request
from pathlib import Path
from diagnostics import configure, failure

BASE=Path(__file__).resolve().parent
DATA=Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"IntrovertCafeSpotify"

def health():
    key=(DATA/"request-key.txt").read_text(encoding="utf-8").strip()
    request=urllib.request.Request("http://127.0.0.1:8787/api/health",headers={"Authorization":"Bearer "+key})
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request,timeout=2) as response:
        return json.load(response)

def restart(logger, require_obs=False, stop=None, launch=None, probe=health, sleep=time.sleep, clock=time.monotonic):
    if stop is None:
        stop=lambda: subprocess.run([sys.executable,str(BASE/"app.pyw"),"--stop"],cwd=BASE,timeout=35,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).returncode
    if launch is None:
        launch=lambda: subprocess.Popen([sys.executable,str(BASE/"app.pyw")]+(["--require-obs"] if require_obs else []),cwd=BASE,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    logger.info("Restart requested require_obs=%s",require_obs)
    try:
        if stop()!=0:
            logger.error("Restart cancelled: shutdown not confirmed; see bridge-stop.log")
            return 1
        logger.info("Old bridge stopped; starting new bridge")
        child=launch()
        end=clock()+35
        while clock()<end:
            if child.poll() is not None:
                logger.error("Restart failed: new bridge exited code=%s",child.returncode)
                return 2
            try:
                status=probe()
                if status.get("ledger_ready") and status.get("extension_connected") and status.get("request_capable"):
                    logger.info("Restart confirmed: request extension connected; requests_enabled=%s",status.get("requests_enabled"))
                    return 0
            except (OSError,ValueError):pass
            sleep(.5)
        logger.warning("Restart launched but request extension did not reconnect within 35 seconds. Check Spotify and bridge.log.")
        return 3
    except Exception as e:
        logger.error("Restart failed: %s",failure(e))
        return 4

def main():
    DATA.mkdir(parents=True,exist_ok=True)
    logger=configure(DATA,"bridge-restart.log")
    # Per-user mutex released by Windows even if the launcher is interrupted.
    if os.name=="nt":
        import msvcrt
        with (DATA/"bridge-restart.lock").open("a+b") as f:
            f.seek(0,2)
            if f.tell()==0:f.write(b"0");f.flush()
            f.seek(0)
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:
                logger.info("Restart already running");return 5
            try:return restart(logger,"--require-obs" in sys.argv)
            finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
    return restart(logger,"--require-obs" in sys.argv)

if __name__=="__main__":raise SystemExit(main())
