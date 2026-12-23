"""Authenticated local bridge for metadata and normal Spotify queue operations."""
import base64
import hmac
import json
import re
import secrets
import time
import threading
from urllib.parse import urlsplit
from websockets.sync.server import serve
from websockets.exceptions import ConnectionClosed
from diagnostics import log, request_id, failure

VERSION = 1
PORT = 8788
FRESH_SECONDS = 12  # Metadata freshness, not connection lifetime.
HEARTBEAT_TIMEOUT = 90
RECONNECT_WAIT = 10
REQUEST_BUDGET = 23  # Stay within existing Streamer.bot 25-second HTTP deadline.
RESULT_WAIT = 21
def text_field(v, limit=500):
    return v.strip()[:limit] if isinstance(v, str) else ""
def normalize_track(value):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("Invalid track")
    title = text_field(value.get("title"))
    uri = text_field(value.get("uri"))
    if not title or not re.fullmatch(r"spotify:track:[A-Za-z0-9]{22}", uri):
        return None
    if not isinstance(value.get("playing"), bool):
        raise ValueError("Invalid playback state")
    cover = text_field(value.get("cover"), 2048)
    u = urlsplit(cover)
    if u.scheme != "https" or u.hostname not in ("i.scdn.co", "image-cdn-ak.spotifycdn.com", "image-cdn-fa.spotifycdn.com", "mosaic.scdn.co", "image-cdn.spotifycdn.com") or u.username or u.password:
        cover = ""
    return dict(id=uri, title=title, artists=text_field(value.get("artists")), cover=cover, album=text_field(value.get("album")),
                link="https://open.spotify.com/track/"+uri.split(":")[-1], playing=value["playing"])

def persistent_token(path):
    if path.exists():
        token = path.read_text(encoding="utf-8").strip()
        if re.fullmatch(r"[a-f0-9]{64}", token):
            return token
        raise ValueError("Invalid bridge key; remove bridge-key.txt then reinstall extension.")
    token = secrets.token_hex(32)
    try:
        with path.open("x", encoding="utf-8") as f: f.write(token)
    except FileExistsError:
        return persistent_token(path)
    return token

class Bridge:
    def __init__(self, token, controller, port=PORT):
        self.token=token; self.c=controller; self.port=port; self.server=None; self.thread=None
        self.lock=threading.Lock(); self.changed=threading.Condition(self.lock)
        self.active=None; self.capable=False; self.waiters={}
        self.last_message=0; self.last_heartbeat=0; self.paired_at=0
        self.pair_count=0; self.stopping=False; self.extension_release=""; self.last_disconnect=0
    def start(self):
        self.server=serve(self.handle, "127.0.0.1", self.port, max_size=16384, open_timeout=5,
                          ping_interval=15, ping_timeout=HEARTBEAT_TIMEOUT, close_timeout=1, compression=None)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        log.info("WS listening port=%s",self.server.socket.getsockname()[1])
    def handle(self, ws):
        reason="session ended"; paired_at=0
        try:
            hello=json.loads(ws.recv(timeout=5))
            if not isinstance(hello,dict) or hello.get("type")!="hello" or hello.get("version")!=VERSION or not isinstance(hello.get("key"),str) or not hmac.compare_digest(hello["key"].encode(),self.token.encode()):
                reason="pairing rejected"; log.warning("WS pairing rejected"); ws.close(1008,"Pairing failed"); return
            # Send ready before exposing the session to request dispatchers.
            with self.changed:
                if self.stopping: return
                previous=self.active
                ws.send(json.dumps({"type":"ready","version":VERSION,"settings":self.c.cfg,
                                    "request_diagnostics":True,"heartbeat_timeout_ms":HEARTBEAT_TIMEOUT*1000}))
                self.active=ws; self.capable=hello.get("song_requests") is True
                paired_at=time.monotonic()
                self.paired_at=self.last_message=self.last_heartbeat=paired_at
                self.pair_count+=1
                release=hello.get("release","")
                self.extension_release=release if isinstance(release,str) and re.fullmatch(r"\d+\.\d+\.\d+",release) else "legacy"
                log.info("WS paired request_capable=%s release=%s session=%d",self.capable,self.extension_release,self.pair_count)
                if self.last_disconnect:
                    log.info("WS reconnected gap_ms=%d",int((paired_at-self.last_disconnect)*1000))
                    self.last_disconnect=0
                self.changed.notify_all()
            if previous is not None and previous is not ws:
                log.info("WS replacing existing session")
                previous.close(1000,"New extension session")
            while True:
                data=json.loads(ws.recv(timeout=HEARTBEAT_TIMEOUT))
                if not isinstance(data,dict): raise ValueError("Invalid message")
                now=time.monotonic()
                with self.lock:
                    if self.active is not ws:return
                    gap=now-self.last_message
                    if gap>=8: log.warning("WS delayed message gap_ms=%d",int(gap*1000))
                    self.last_message=now
                    if data.get("type")=="heartbeat":
                        gap=now-self.last_heartbeat
                        if gap>=8: log.warning("WS delayed heartbeat gap_ms=%d",int(gap*1000))
                        self.last_heartbeat=now
                if data.get("type")=="heartbeat":
                    ws.send('{"type":"heartbeat_ack"}')
                    continue
                if data.get("type")=="song_progress":
                    stage=data.get("stage")
                    with self.lock:
                        waiter=self.waiters.get(request_id(data.get("id")))
                        if waiter and waiter["ws"] is ws and stage in ("received","lookup","queue","queue_timeout","lookup_failed","queue_failed","busy"):
                            log.info("SR id=%s extension_stage=%s",request_id(data.get("id")),stage)
                    continue
                if data.get("type")=="song_result":
                    with self.lock:
                        waiter=self.waiters.get(data.get("id"))
                        if waiter and waiter["ws"] is ws:
                            status=data.get("status")
                            if status not in ("queued","rejected","uncertain"): status="uncertain"
                            title=text_field(data.get("title"),300); artists=text_field(data.get("artists"),300)
                            uri=text_field(data.get("uri"),100)
                            if status=="queued" and not re.fullmatch(r"spotify:track:[A-Za-z0-9]{22}",uri): status="uncertain"
                            waiter["result"]=dict(status=status,message=text_field(data.get("message"),300) or "No details",title=title,artists=artists,uri=uri)
                            diagnostic=text_field(data.get("search_diagnostic"),5000)
                            if diagnostic and status=="rejected": waiter["result"]["search_diagnostic"]=diagnostic
                            log.info("SR id=%s extension_result=%s",request_id(data.get("id")),status)
                            waiter["event"].set()
                        else: log.warning("SR id=%s late or unmatched result",request_id(data.get("id")))
                    continue
                if data.get("type")=="shutdown":
                    with self.lock:
                        if self.active is not ws:return
                        ws.send(json.dumps({"type":"shutdown_ack"}))
                        self.c.stop.set()
                    return
                if data.get("type")=="obs_config":
                    try:
                        with self.lock:
                            if self.active is not ws: return
                            result=self.c.obs.config(data.get("config"))
                        ws.send(json.dumps({"type":"obs_config","ok":True,"obs":result}))
                    except (ValueError,OSError,TypeError) as e:
                        ws.send(json.dumps({"type":"obs_config","ok":False,"error":str(e)}))
                    continue
                if data.get("type") in ("styles","select_style"):
                    try:
                        with self.lock:
                            if self.active is not ws: return
                            result=self.c.select_style(data.get("id")) if data["type"]=="select_style" else self.c.style_list()
                        ws.send(json.dumps({"type":"styles","ok":True,"selected":data["type"]=="select_style",**result}))
                    except (ValueError,OSError,TypeError,KeyError) as e:
                        ws.send(json.dumps({"type":"styles","ok":False,"error":str(e)}))
                    continue
                if data.get("type")=="open_repository":
                    with self.lock:
                        if self.active is not ws:return
                    import webbrowser
                    threading.Thread(target=webbrowser.open,args=("https://github.com/Maidehnless/Maidehnless-Dynamic-Interactive-Control-Kit",),daemon=True).start()
                    continue
                if data.get("type")=="open_editor":
                    with self.lock:
                        if self.active is not ws: return
                        self.c.open_editor(data.get("mode"))
                    continue
                if data.get("type")=="settings":
                    try:
                        with self.lock:
                            if self.active is not ws: return
                            self.c.config(data.get("settings"))
                        ws.send(json.dumps({"type":"settings","ok":True,"settings":self.c.cfg}))
                    except (ValueError,OSError) as e:
                        ws.send(json.dumps({"type":"settings","ok":False,"error":str(e)}))
                    continue
                if data.get("type")!="snapshot" or "track" not in data:
                    raise ValueError("Invalid snapshot")
                track=normalize_track(data["track"])
                with self.lock:
                    if self.active is not ws: return
                    self.c.update_spicetify(track)
                ws.send('{"type":"ack"}')
        except (ConnectionClosed, TimeoutError, ValueError, TypeError, UnicodeError, OSError) as e:
            reason=failure(e)
            if isinstance(e,ConnectionClosed): reason+=" code="+str(e.rcvd.code if e.rcvd else 1006)
        except Exception as e:
            reason=failure(e);log.error("WS unexpected failure %s",reason)
        finally:
            with self.changed:
                if self.active is ws:
                    self.active=None; self.capable=False
                    self.last_disconnect=time.monotonic()
                    self.c.disconnect_spicetify()
                    self.changed.notify_all()
                if paired_at:
                    log.info("WS disconnected reason=%s duration_ms=%d",reason,int((time.monotonic()-paired_at)*1000))
                for waiter in self.waiters.values():
                    if waiter["ws"] is ws: waiter["event"].set()
            try: ws.close()
            except Exception: pass
    def health(self):
        with self.lock:
            return {"extension_connected":self.active is not None,"request_capable":self.capable,
                    "extension_release":self.extension_release if self.active else "",
                    "session_count":self.pair_count,
                    "last_message_age_ms":int((time.monotonic()-self.last_message)*1000) if self.active else None,
                    "inflight":len(self.waiters),"requests_enabled":bool(self.c.cfg.get("requests_enabled"))}
    def request_song(self,id,kind,value):
        start=time.monotonic()
        with self.changed:
            if not self.active or not self.capable:
                log.info("SR id=%s waiting for extension connected=%s capable=%s",id,bool(self.active),self.capable)
                self.changed.wait_for(lambda:self.stopping or (self.active is not None and self.capable),timeout=RECONNECT_WAIT)
            ws=self.active
            if self.stopping or not ws or not self.capable:
                log.warning("SR id=%s not dispatched connected=%s capable=%s waited_ms=%d",id,bool(ws),self.capable,int((time.monotonic()-start)*1000))
                message=("Local bridge is shutting down." if self.stopping else
                         "Spotify extension is connected but does not support song requests. Reinstall the extension." if ws else
                         "Spotify request extension is disconnected. Wait for Spotify to reconnect or use ?sr_fix.")
                return dict(status="rejected",message=message)
            if not self.c.cfg.get("requests_enabled"):
                return dict(status="rejected",message="Song requests are disabled in Spotify.")
            if id in self.waiters:
                return dict(status="uncertain",message="This request is already processing.")
            waiter=dict(ws=ws,event=threading.Event(),result=None)
            self.waiters[id]=waiter
        try:
            remaining=min(RESULT_WAIT,REQUEST_BUDGET-(time.monotonic()-start))
            deadline=time.monotonic()+remaining
            log.info("SR id=%s dispatch kind=%s waited_ms=%d",id,kind,int((time.monotonic()-start)*1000))
            # Only one transmission attempt. Even a send failure may have reached Spotify.
            ws.send(json.dumps(dict(type="song_request",id=id,kind=kind,value=value,
                                    expires_at_ms=int((time.time()+remaining)*1000))))
            confirmed=waiter["event"].wait(max(0,deadline-time.monotonic()))
            if waiter["result"]: return waiter["result"]
            log.warning("SR id=%s no result reason=%s",id,"session ended" if confirmed else "timeout")
            return dict(status="uncertain",message="Spotify did not confirm the result. Check the queue before retrying.")
        except (ConnectionClosed,OSError) as e:
            log.warning("SR id=%s send failed %s",id,failure(e))
            return dict(status="uncertain",message="Spotify connection lost. Check the queue before retrying.")
        finally:
            with self.lock: self.waiters.pop(id,None)
    def stop(self):
        with self.changed:
            self.stopping=True; active=self.active
            self.changed.notify_all()
        if active:
            try: active.close(1001,"App closing")
            except Exception: pass
        if self.server: self.server.shutdown()
