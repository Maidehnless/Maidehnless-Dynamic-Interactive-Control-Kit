import importlib.machinery, importlib.util, unittest, tempfile, time, json, os, urllib.request
from pathlib import Path
from unittest.mock import patch
from websockets.sync.client import connect
from websockets.exceptions import ConnectionClosed
import bridge, installer, request_input
loader=importlib.machinery.SourceFileLoader("app","app.pyw")
spec=importlib.util.spec_from_loader(loader.name,loader)
app=importlib.util.module_from_spec(spec); loader.exec_module(app)
URI="spotify:track:4iV5W9uYEdYUVa79Axb7Rh"
RAW=dict(uri=URI,title="Coffee",artists="A, B",cover="https://i.scdn.co/image/test",playing=True)
class Tests(unittest.TestCase):
    def setUp(self):
        self.c=app.Controller();self.c.cfg=app.DEFAULT.copy()
    def test_normalization(self):
        self.assertEqual(bridge.normalize_track(RAW)["artists"],"A, B")
        self.assertEqual(bridge.normalize_track({**RAW,"cover":"https://evil.test/image"})["cover"],"")
        self.assertIsNone(bridge.normalize_track({**RAW,"uri":"spotify:ad:123"}))
        self.assertIsNone(bridge.normalize_track(None))
    def test_source_priority(self):
        t=bridge.normalize_track(RAW); self.c.update_fallback(t)
        self.assertIsNone(self.c.current()[0]);self.c.cfg["use_fallback"]=True
        self.assertIn("Windows",self.c.current()[1])
        self.c.update_spicetify(None)
        self.assertIsNone(self.c.public()["track"])
        self.c.update_spicetify(t)
        self.assertEqual(self.c.public()["track"]["title"],"Coffee")
        self.c.last_success-=20
        self.assertIn("Windows",self.c.current()[1])
        self.c.fallback_time-=20; self.assertIsNone(self.c.public()["track"])
    def test_pause(self):
        self.c.update_spicetify(bridge.normalize_track({**RAW,"playing":False}))
        self.assertIsNone(self.c.public()["track"])
        self.c.cfg["hide_paused"]=False; self.assertFalse(self.c.public()["track"]["playing"])
    def test_bridge(self):
        b=bridge.Bridge("a"*64,self.c,port=0);b.start()
        port=b.server.socket.getsockname()[1];url="ws://127.0.0.1:"+str(port)
        try:
            with connect(url) as ws:
                ws.send(json.dumps(dict(type="hello",version=1,key="wrong")))
                with self.assertRaises(ConnectionClosed):ws.recv(timeout=2)
            with connect(url) as ws:
                ws.send(json.dumps(dict(type="hello",version=1,key="a"*64)))
                self.assertEqual(json.loads(ws.recv(timeout=2))["type"],"ready")
                ws.send(json.dumps(dict(type="snapshot",track=RAW)))
                self.assertEqual(json.loads(ws.recv(timeout=2))["type"],"ack")
                self.assertEqual(self.c.public()["track"]["title"],"Coffee")
                ws.send(json.dumps(dict(type="snapshot",track=None)))
                ws.recv(timeout=2)
                self.assertIsNone(self.c.public()["track"])
            for _ in range(20):
                if self.c.current()[1]=="Waiting for Spicetify":break
                time.sleep(.05)
            self.assertEqual(self.c.current()[1],"Waiting for Spicetify")
            with connect(url) as ws:
                ws.send(json.dumps(dict(type="hello",version=1,key="a"*64))); ws.recv(timeout=2)
                ws.send(json.dumps(dict(type="snapshot",track=RAW)));ws.recv(timeout=2)
                self.assertEqual(self.c.public()["track"]["title"],"Coffee")
        finally:b.stop()
    def test_settings_round_trip(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(app,"SETTINGS",Path(folder)/"settings.json"):
            b=bridge.Bridge("a"*64,self.c,port=0);b.start()
            try:
                with connect("ws://127.0.0.1:"+str(b.server.socket.getsockname()[1])) as ws:
                    ws.send(json.dumps(dict(type="hello",version=1,key="a"*64)))
                    self.assertEqual(json.loads(ws.recv(timeout=2))["settings"]["width"],640)
                    ws.send(json.dumps(dict(type="settings",settings={**self.c.cfg,"width":786})))
                    self.assertTrue(json.loads(ws.recv(timeout=2))["ok"])
                    self.assertEqual(self.c.public()["style"]["width"],786)
                    self.assertEqual(app.load_settings()["width"],786)
                    ws.send(json.dumps(dict(type="settings",settings={**self.c.cfg,"width":-50})))
                    self.assertFalse(json.loads(ws.recv(timeout=2))["ok"])
                    self.assertEqual(self.c.cfg["width"],786)
            finally:b.stop()
    def test_http(self):
        s=app.serve(self.c)
        try:
            self.c.update_spicetify(bridge.normalize_track(RAW))
            with urllib.request.urlopen("http://127.0.0.1:8787/api/now-playing") as r:
                data=json.load(r);self.assertEqual(data["track"]["title"],"Coffee");self.assertNotIn("key",data)
            with urllib.request.urlopen("http://127.0.0.1:8787/overlay?demo=1") as r:
                self.assertIn(b"Album artwork",r.read())
        finally:s.shutdown();s.server_close()
    def test_pairing_key(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"key"; token=bridge.persistent_token(p)
            self.assertEqual(len(token),64);self.assertEqual(bridge.persistent_token(p),token)
    def test_installer(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,{"APPDATA":folder}), patch.object(installer,"cli_path",return_value="spicetify"),patch.object(installer.subprocess,"run") as run:
            run.return_value.returncode=0;run.return_value.stdout="ok"
            base=Path.cwd();ext=Path(folder)/"spicetify"/"Extensions";ext.mkdir(parents=True);(ext/"existing.js").write_text("keep")
            installer.install(base,"a"*64,lambda x:None)
            self.assertIn("a"*64,(ext/installer.FILENAME).read_text());self.assertEqual((ext/"existing.js").read_text(),"keep")
            self.assertEqual(run.call_args_list[0].args[0],["spicetify","config","extensions",installer.FILENAME])
            installer.install(base,"a"*64,lambda x:None,remove=True)
            self.assertFalse((ext/installer.FILENAME).exists());self.assertTrue((ext/"existing.js").exists())
    def test_future_request_validation(self):
        self.assertEqual(request_input.classify_request(URI),("track",URI.split(":")[-1]))
        with self.assertRaises(ValueError):request_input.classify_request("spotify:playlist:abc")
if __name__=="__main__":unittest.main()
