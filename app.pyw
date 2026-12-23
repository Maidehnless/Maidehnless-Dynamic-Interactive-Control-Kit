import json, os, re, queue, threading, time, webbrowser, hmac, urllib.request
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from diagnostics import configure, log, failure, request_id
import protocol, bridge, installer, media_fallback, settings, song_requests, lifecycle, design, styles, obs_sync

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "IntrovertCafeSpotify"
DATA.mkdir(parents=True, exist_ok=True)
SETTINGS = BASE / "settings.json"
DESIGN = BASE / "design.json"
STYLE_DIR = BASE / "styles"
OBS_CONFIG = BASE / "obs-sync.json"
DIALOG_LOCK = threading.Lock()
DEFAULT = settings.DEFAULT
URL = "http://127.0.0.1:8787/overlay"
KEY_FILE = DATA / "bridge-key.txt"
REQUEST_KEY_FILE = DATA / "request-key.txt"

def load_settings(): return settings.load(SETTINGS)

def create_json_once(path,value):
    """Create missing user data, never overwrite existing settings."""
    payload=json.dumps(value,indent=2,ensure_ascii=False)
    try:
        with path.open("x",encoding="utf-8") as f:f.write(payload)
    except FileExistsError:pass

def initialize_configuration():
    """Defaults live in code; keep portable user files and migrate legacy data once."""
    import shutil
    for target in (SETTINGS,DESIGN):
        old=DATA/target.name
        if not target.exists() and old.exists():
            # Exclusive creation prevents a concurrent launch from replacing user data.
            try:
                with old.open("rb") as source,target.open("xb") as out:shutil.copyfileobj(source,out)
            except FileExistsError:pass
    create_json_once(SETTINGS,settings.DEFAULT)
    obs_default={k:v for k,v in obs_sync.DEFAULT.items() if k!="password"}
    obs_default.update(quality=2,protectedPassword="")
    create_json_once(OBS_CONFIG,obs_default)
    active=None
    if DESIGN.exists():
        try:active=design.validate(json.loads(DESIGN.read_text(encoding="utf-8")))
        except (OSError,ValueError,TypeError,KeyError):
            log.warning("Existing design could not be read; leaving original file untouched")
    migrated=styles.migrate(STYLE_DIR,DATA/"Saved Designs",active)
    if not DESIGN.exists():
        create_json_once(DESIGN,migrated or styles.template(STYLE_DIR,"espresso"))
    elif active is not None and migrated!=active:
        # One-time legacy migration only. Do not rewrite an ordinary existing design at startup.
        design.save(DESIGN,migrated)

class Controller:
    def __init__(self):
        self.lock=threading.RLock(); self.cfg=load_settings()
        self.design=design.load(DESIGN,self.cfg)
        self.track=None; self.last_success=0; self.rich_track=None; self.rich_time=0
        self.fallback=None; self.fallback_time=0; self.fallback_status="Waiting for Windows media"
        self.stop=threading.Event()
        self.obs=obs_sync.Synchroniser(OBS_CONFIG,self.dimensions,self.stop)
    def dimensions(self):
        with self.lock: return self.design["width"],self.design["height"]
    def update_spicetify(self,track):
        with self.lock:
            if track:
                prev=self.rich_track
                if prev and prev["id"]==track["id"]:
                    track={**track}
                    old=prev["artists"]; new=track["artists"]
                    if not new or (new!=old and set(new.split(", ")).issubset(set(old.split(", ")))): track["artists"]=old
                    for k in ("album","cover","link"):
                        if not track.get(k):track[k]=prev.get(k,"")
                self.rich_track=track;self.rich_time=time.monotonic()
            self.track=track; self.last_success=time.monotonic()
    def disconnect_spicetify(self):
        with self.lock: self.track=None; self.last_success=0
    def update_fallback(self,track):
        with self.lock:
            self.fallback=track; self.fallback_time=time.monotonic()
            self.fallback_status="Spotify media session found" if track else "No Spotify media session"
    def fallback_error(self,message):
        with self.lock:
            self.fallback=None; self.fallback_time=0; self.fallback_status=message
    def current(self):
        with self.lock:
            now=time.monotonic()
            if self.last_success and now-self.last_success<bridge.FRESH_SECONDS:
                return self.track,"Spicetify connected"
            if self.cfg["use_fallback"] and self.fallback_time and now-self.fallback_time<8 and self.fallback:
                t=self.fallback;rich=self.rich_track
                if rich and now-self.rich_time<30 and rich["title"].casefold()==t["title"].casefold() and (not t.get("album") or not rich.get("album") or t["album"].casefold()==rich["album"].casefold()) and (t["artists"].casefold()==rich["artists"].casefold() or rich["artists"].casefold().startswith(t["artists"].casefold()+", ")):
                    t={**t,**rich,"playing":t["playing"]}
                return t,"Windows fallback (Spicetify disconnected)"
            return None,"Waiting for Spicetify"
    def public(self,demo=False,preview=False):
        with self.lock:
            track,_=self.current()
            if demo or (preview and not track): track={"title":"Midnight at the Cafe","artists":"Example Artist, Guest Artist","album":"The Cafe Sessions","cover":"","link":"","playing":True,"id":"demo"}
            paused=bool(track and not track["playing"])
            if paused and self.cfg["hide_paused"] and not preview: track=None
            return {"track":track,"paused":paused,"design":self.design,"style":{k:v for k,v in self.cfg.items() if k not in ("start_hidden","use_fallback","requests_enabled")}}
    def style_list(self):
        with self.lock:
            return {**styles.listing(STYLE_DIR),"active":self.design.get("styleId",""),
                    "width":self.design["width"],"height":self.design["height"],"obs":self.obs.snapshot()}
    def select_style(self,id):
        with self.lock:
            self.design=design.save(DESIGN,styles.read(STYLE_DIR,id))
            self.obs.notify()
            return self.style_list()
    def save_style(self,value):
        if not isinstance(value,dict): raise ValueError("Invalid save request")
        clean=design.validate(value.get("design"))
        if clean["mode"] not in ("preset","developer"): raise ValueError("Unsupported editor mode")
        suggestion=value.get("name") or clean.get("presetName") or "My overlay"
        if not DIALOG_LOCK.acquire(blocking=False): raise ValueError("A Save As dialog is already open.")
        try:
            selection=styles.choose_file(STYLE_DIR,suggestion)
            if selection is None: return {"cancelled":True}
            name,replace=selection
            with self.lock:
                saved=styles.write(STYLE_DIR,name,clean,replace=replace)
                self.design=design.save(DESIGN,saved)
                self.obs.notify()
                return {"name":saved["presetName"],"design":self.design}
        finally: DIALOG_LOCK.release()
    def save_design(self,value):
        if isinstance(value,dict) and value.get("mode")=="preset": raise ValueError("Save templates as a named copy")
        with self.lock:
            self.design=design.save(DESIGN,value)
            self.obs.notify()
            return self.design
    def open_editor(self,mode):
        if mode not in ("customise","developer"): raise ValueError("Unknown editor")
        with self.lock:
            if mode=="customise" and self.design["mode"] in ("developer","visual"): mode="developer"
        threading.Thread(target=webbrowser.open,args=("http://127.0.0.1:8787/"+mode,),daemon=True).start()
    def config(self,cfg):
        if not isinstance(cfg,dict): raise ValueError("Invalid settings")
        with self.lock:
            cfg=settings.validate({**self.cfg,**cfg})
            tmp=SETTINGS.with_suffix(".tmp"); tmp.write_text(json.dumps(cfg,indent=2),encoding="utf-8"); tmp.replace(SETTINGS); self.cfg=cfg

def serve(controller,requests=None,request_key=None,health=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a): pass
        def send(self,code,body,mime):
            self.send_response(code); self.send_header("Content-Type",mime); self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff"); self.send_header("Content-Length",str(len(body))); self.end_headers()
            try: self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError): pass
        def json_reply(self,code,data):
            self.send(code,json.dumps(data).encode(),"application/json")
        def authorized(self):
            header=self.headers.get("Authorization","")
            return bool(request_key and hmac.compare_digest(header.encode(),("Bearer "+request_key).encode())
                        and self.headers.get("Host")=="127.0.0.1:8787" and not self.headers.get("Origin"))
        def do_POST(self):
            if self.path in ("/api/design","/api/design/validate","/api/styles/save"):
                # Browser-only mutation: same-origin JSON, no cross-origin requests.
                if self.headers.get("Host")!="127.0.0.1:8787" or self.headers.get("Origin")!="http://127.0.0.1:8787":
                    self.json_reply(403,{"error":"Open the local editor to save designs."}); return
                try:
                    size=int(self.headers.get("Content-Length","0"))
                    if not 0<size<=800000 or self.headers.get("Content-Type","").split(";")[0].strip()!="application/json": raise ValueError("Invalid design body")
                    self.connection.settimeout(5)
                    value=json.loads(self.rfile.read(size))
                    self.json_reply(200,controller.save_style(value) if self.path=="/api/styles/save" else design.validate(value) if self.path.endswith("/validate") else controller.save_design(value))
                except (ValueError,UnicodeError,OSError,TypeError) as e:
                    self.json_reply(400,{"error":str(e)})
                return
            if not self.authorized():
                if self.path=="/api/song-request": log.warning("SR HTTP 403 authentication failed")
                self.json_reply(403,{"status":"rejected","message":"Invalid local request key."}); return
            if self.path=="/api/shutdown":
                log.info("Shutdown requested via HTTP"); self.json_reply(200,{"status":"stopping"}); controller.stop.set(); return
            if self.path!="/api/song-request" or requests is None:
                self.json_reply(404,{"status":"rejected","message":"Not found."}); return
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<=4096 or self.headers.get("Content-Type","").split(";")[0].strip().lower()!="application/json":
                    raise ValueError("Expected a small JSON body.")
                self.connection.settimeout(5)
                data=json.loads(self.rfile.read(size))
            except (ValueError,UnicodeError,OSError) as e:
                log.warning("SR HTTP 400 invalid JSON"); self.json_reply(400,{"status":"rejected","message":"Invalid JSON request."}); return
            rid=request_id(data.get("redemption_id")) if isinstance(data,dict) else "invalid"
            start=time.monotonic();log.info("SR id=%s HTTP received",rid)
            try: reply=requests.submit(data)
            except Exception as e:
                log.error("SR id=%s HTTP 500 %s",rid,failure(e))
                self.json_reply(500,{"status":"uncertain","message":"Bridge error. Check Spotify queue before retrying."}); return
            log.info("SR id=%s HTTP 200 status=%s duplicate=%s duration_ms=%d",rid,reply.get("status"),bool(reply.get("duplicate")),int((time.monotonic()-start)*1000))
            self.json_reply(200,reply)
        def do_GET(self):
            if self.headers.get("Host") != "127.0.0.1:8787":
                self.send(403,b"Invalid host","text/plain"); return
            u=urlsplit(self.path)
            if u.path in ("/overlay","/"):
                self.send(200,(BASE/"overlay/index.html").read_bytes(),"text/html; charset=utf-8"); return
            if u.path in ("/customise","/developer"):
                self.send(200,(BASE/"editor/index.html").read_bytes(),"text/html; charset=utf-8"); return
            if u.path=="/api/design":
                with controller.lock: value=controller.design
                self.json_reply(200,value); return
            if u.path=="/api/styles":
                self.json_reply(200,controller.style_list()); return
            if u.path=="/api/style":
                try:
                    with controller.lock: value=styles.read(STYLE_DIR,parse_qs(u.query).get("id",[""])[0])
                    self.json_reply(200,value)
                except (OSError,ValueError,KeyError,TypeError): self.json_reply(404,{"error":"Style not found"})
                return
            if u.path in ("/editor/editor.js","/editor/editor.css","/editor/geometry.js","/overlay/renderer.js","/overlay/presets.js","/overlay/transitions.js"):
                name=u.path.lstrip("/")
                self.send(200,(BASE/name).read_bytes(),"text/css" if name.endswith("css") else "application/javascript"); return
            if u.path in ("/overlay/style.css","/overlay/overlay.js"):
                name=u.path.rsplit("/",1)[1]
                self.send(200,(BASE/"overlay"/name).read_bytes(),"text/css" if name.endswith("css") else "application/javascript"); return
            if u.path=="/api/health":
                if not self.authorized() or health is None: self.json_reply(403,{"error":"Unauthorized or unavailable"}); return
                self.json_reply(200,health()); return
            if u.path=="/api/song-requests":
                if not self.authorized() or requests is None: self.json_reply(403,{"message":"Invalid local request key."}); return
                self.json_reply(200,requests.recent()); return
            if u.path=="/api/now-playing":
                self.send(200,json.dumps(controller.public(parse_qs(u.query).get("demo")==["1"],parse_qs(u.query).get("preview")==["1"])).encode(),"application/json"); return
            self.send(404,b"Not found","text/plain")
    server=ThreadingHTTPServer(("127.0.0.1",8787),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server

def main():
    import sys
    if "--protocol" in sys.argv:
        # Protocol invocations may carry untrusted text. Accept only two exact URIs.
        if len(sys.argv)!=3 or sys.argv[1]!="--protocol": return 1
        try: require=protocol.parse(sys.argv[2])
        except ValueError:return 1
        sys.argv=[sys.argv[0]]+(["--require-obs"] if require else [])
    if "--stop" in sys.argv:
        import socket
        def listening(port):
            try:
                with socket.create_connection(("127.0.0.1",port),timeout=.3):return True
            except OSError:return False
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        error=""
        if not any(listening(p) for p in (8787,8788)):return 0
        for attempt in range(2):
            try:
                key=REQUEST_KEY_FILE.read_text(encoding="utf-8").strip()
                req=urllib.request.Request("http://127.0.0.1:8787/api/shutdown",data=b"",headers={"Authorization":"Bearer "+key},method="POST")
                with opener.open(req,timeout=3):pass
                for _ in range(40):
                    if not any(listening(p) for p in (8787,8788)):return 0
                    time.sleep(.25)
                error="Shutdown accepted but bridge ports remain open."
            except Exception as e:
                error=str(e)
                if not any(listening(p) for p in (8787,8788)):return 0
        (DATA/"bridge-stop.log").write_text(error,encoding="utf-8")
        return 1
    if "--install" in sys.argv or "--remove" in sys.argv:
        token=bridge.persistent_token(KEY_FILE)
        logpath=DATA/"extension-install.log"
        with logpath.open("w",encoding="utf-8") as f:
            def install_log(msg):
                print(msg); f.write(str(msg)+"\n"); f.flush()
            try:
                installer.install(BASE,token,install_log,"--remove" in sys.argv)
                try:protocol.configure(BASE,"--remove" in sys.argv)
                except (OSError,ValueError) as e:install_log("Optional Spotify launch protocol unavailable: "+str(e))
            except Exception as e:
                install_log(str(e)); return 1
        return 0
    configure(DATA)
    log.info("Bridge starting version=1.0.5 require_obs=%s","--require-obs" in sys.argv)
    # Keep keys and request ledger at their existing integration paths. Styles and
    # overlay settings are portable alongside the bridge and its launch scripts.
    try:
        initialize_configuration()
    except (OSError,ValueError,TypeError) as e:
        log.error("Bridge startup failed %s",failure(e))
        (DATA/"bridge-error.log").write_text(str(e),encoding="utf-8")
        return 1
    c=Controller(); server=None; ws=None
    try:
        token=bridge.persistent_token(KEY_FILE)
        key=bridge.persistent_token(REQUEST_KEY_FILE)
        ws=bridge.Bridge(token,c)
        # Claim the HTTP port before touching the durable request ledger.
        class LazyRequests:
            target=None
            def submit(self,data):
                return self.target.submit(data) if self.target else {"status":"rejected","message":"Starting bridge."}
            def recent(self): return self.target.recent() if self.target else []
        lazy=LazyRequests(); server=serve(c,lazy,key,lambda: {**ws.health(),"ledger_ready":lazy.target is not None,"require_obs":"--require-obs" in sys.argv})
        lazy.target=song_requests.Requests(DATA/"song-requests.sqlite3",ws,c); ws.start()
        log.info("HTTP and request ledger ready")
    except Exception as e:
        if server: server.shutdown(); server.server_close()
        log.error("Bridge startup failed %s",failure(e))
        (DATA/"bridge-error.log").write_text(str(e),encoding="utf-8")
        return 1
    obs_worker=threading.Thread(target=c.obs.run,daemon=True)
    obs_worker.start()
    threading.Thread(target=media_fallback.run,args=(c,c.stop),daemon=True).start()
    threading.Thread(target=lifecycle.watch,args=(c.stop,"--require-obs" in sys.argv),daemon=True).start()
    try:
        c.stop.wait()
    finally:
        log.info("Bridge stopping"); c.stop.set(); c.obs.notify(); ws.stop(); server.shutdown(); server.server_close(); obs_worker.join(timeout=4)
    return 0

if __name__=="__main__": raise SystemExit(main())
