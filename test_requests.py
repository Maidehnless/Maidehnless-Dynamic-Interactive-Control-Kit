import unittest,tempfile,threading,json,queue,time,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
from websockets.sync.client import connect
import song_requests,bridge,lifecycle
from test_core import app,RAW,URI
class RequestsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.c=app.Controller(); self.c.cfg=app.DEFAULT.copy()
        self.b=bridge.Bridge("a"*64,self.c,port=0);self.b.start()
        self.url="ws://127.0.0.1:"+str(self.b.server.socket.getsockname()[1])
        self.store=song_requests.Requests(Path(self.tmp.name)/"ledger.db",self.b,self.c)
        self.s=app.serve(self.c,self.store,"b"*64,self.b.health)
    def tearDown(self):
        self.s.shutdown();self.s.server_close();self.b.stop();self.tmp.cleanup()
    def post(self,id="test-1",input="coffee artist",key="b"*64):
        req=urllib.request.Request("http://127.0.0.1:8787/api/song-request",
            data=json.dumps(dict(redemption_id=id,input=input,viewer="viewer")).encode(),
            headers={"Content-Type":"application/json","Authorization":"Bearer "+key})
        with urllib.request.urlopen(req,timeout=23) as r:return json.load(r)
    def test_disabled_auth_and_invalid(self):
        with self.assertRaises(urllib.error.HTTPError) as e:self.post(key="wrong")
        self.assertEqual(e.exception.code,403)
        self.assertEqual(self.post()["status"],"rejected")
        self.c.cfg["requests_enabled"]=True
        self.assertEqual(self.post("test-2","https://open.spotify.com/album/"+URI.split(":")[-1])["status"],"rejected")
        with patch.object(bridge,"RECONNECT_WAIT",.05):
            self.assertIn("disconnected",self.post("test-3")["message"]) # no extension
    def test_end_to_end(self):
        self.c.cfg["requests_enabled"]=True
        with connect(self.url) as ws:
            ws.send(json.dumps(dict(type="hello",version=1,key="a"*64,song_requests=True)));ws.recv(timeout=2)
            out=queue.Queue()
            t=threading.Thread(target=lambda:out.put(self.post()));t.start()
            msg=json.loads(ws.recv(timeout=2));self.assertEqual(msg["type"],"song_request")
            self.assertEqual(msg["value"],"coffee artist")
            ws.send(json.dumps(dict(type="song_result",id=msg["id"],status="queued",message="Added",uri=URI,title="Coffee",artists="Artist")))
            t.join(3);response=out.get(timeout=1);self.assertEqual(response["status"],"queued")
            again=self.post();self.assertTrue(again["duplicate"]);self.assertEqual(again["title"],"Coffee")
            ledger=song_requests.Requests(Path(self.tmp.name)/"ledger.db",self.b,self.c)
            self.assertEqual(ledger.find("test-1")["status"],"queued")
            t=threading.Thread(target=lambda:out.put(self.post("test-2","https://open.spotify.com/track/"+URI.split(":")[-1])));t.start()
            msg=json.loads(ws.recv(timeout=2));self.assertEqual(msg["kind"],"track")
            ws.close();t.join(3);self.assertEqual(out.get(timeout=1)["status"],"uncertain")
            self.assertTrue(self.post("test-2")["duplicate"])
    def test_health_and_diagnostics(self):
        self.c.cfg["requests_enabled"]=True
        url="http://127.0.0.1:8787/api/health"
        with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(url)
        self.assertEqual(e.exception.code,403)
        def health():
            with urllib.request.urlopen(urllib.request.Request(url,headers={"Authorization":"Bearer "+"b"*64})) as r:return json.load(r)
        self.assertFalse(health()["extension_connected"])
        with connect(self.url) as ws:
            ws.send(json.dumps(dict(type="hello",version=1,key="a"*64,song_requests=True)))
            self.assertTrue(json.loads(ws.recv(timeout=2))["request_diagnostics"])
            self.assertTrue(health()["request_capable"])
            out=queue.Queue()
            with self.assertLogs("dick",level="INFO") as logs:
                t=threading.Thread(target=lambda:out.put(self.post("log-test","private query")));t.start()
                msg=json.loads(ws.recv(timeout=2))
                ws.send(json.dumps(dict(type="song_progress",id=msg["id"],stage="queue")))
                ws.send(json.dumps(dict(type="song_result",id=msg["id"],status="queued",uri=URI)))
                t.join(3);self.assertEqual(out.get(timeout=1)["status"],"queued")
            output=" ".join(logs.output)
            for expected in ("HTTP received","dispatch","extension_stage=queue","extension_result=queued","HTTP 200"):
                self.assertIn(expected,output)
            self.assertNotIn("private query",output)
            self.assertNotIn("b"*64,output)
    def test_pending_recovery(self):
        self.store.record("pending","viewer","coffee",{"status":"pending","message":"test"})
        ledger=song_requests.Requests(Path(self.tmp.name)/"ledger.db",self.b,self.c)
        self.assertEqual(ledger.find("pending")["status"],"uncertain")
    def test_lifecycle(self):
        stop=threading.Event();lifecycle.watch(stop,scan=lambda:set(),interval=0,initial_grace=0);self.assertTrue(stop.is_set())
        stop=threading.Event();states=iter([{"spotify.exe","obs64.exe"},{"spotify.exe"}])
        lifecycle.watch(stop,require_obs=True,scan=lambda:next(states),interval=0,exit_grace=0)
        self.assertTrue(stop.is_set())
if __name__=="__main__":unittest.main()
