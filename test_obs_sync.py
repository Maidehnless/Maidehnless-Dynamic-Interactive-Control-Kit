import json, tempfile, threading, time, unittest, importlib.machinery, importlib.util
from pathlib import Path
from unittest.mock import patch
from websockets.sync.server import serve
from websockets.sync.client import connect
import obs_sync, bridge, styles
loader=importlib.machinery.SourceFileLoader("app","app.pyw")
spec=importlib.util.spec_from_loader(loader.name,loader);app=importlib.util.module_from_spec(spec);loader.exec_module(app)

class MockOBS:
    def __init__(self,password="",port=0):
        self.password=password;self.calls=[];self.identifies=[];self.scenes={};self.groups={};self.collection="Collection One";self.canvas=(2560,1440)
        self.inputs={
            "Now Playing":{"url":"http://127.0.0.1:8787/overlay","width":720,"height":172,"css":"untouched","fps":30},
            "Second copy":{"url":"http://127.0.0.1:8787/overlay","width":200,"height":100},
            "Other browser":{"url":"https://example.com","width":999,"height":999},
            "Preview":{"url":"http://127.0.0.1:8787/overlay?preview=1","width":800,"height":600},
            "Local file":{"url":"http://127.0.0.1:8787/overlay","is_local_file":True,"width":800,"height":600}
        }
        self.server=serve(self.handle,"127.0.0.1",port)
        self.port=self.server.socket.getsockname()[1]
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def handle(self,ws):
        hello={"rpcVersion":1}
        if self.password:hello["authentication"]={"salt":"salt","challenge":"challenge"}
        ws.send(json.dumps({"op":0,"d":hello}))
        try:
            msg=json.loads(ws.recv(timeout=3));self.identifies.append(msg)
            if self.password and msg["d"].get("authentication")!=obs_sync.auth_response(self.password,"salt","challenge"):
                ws.close(4009,"Authentication failed");return
            ws.send(json.dumps({"op":2,"d":{"negotiatedRpcVersion":1}}))
            for raw in ws:
                req=json.loads(raw);d=req["d"];kind=d["requestType"];args=d["requestData"];self.calls.append((kind,args));out={};ok=True
                if kind=="GetInputList":out={"inputs":[{"inputName":n,"inputKind":"browser_source"} for n in self.inputs]}
                elif kind=="GetInputSettings":
                    if args["inputName"] not in self.inputs:ok=False
                    else:out={"inputKind":"browser_source","inputSettings":self.inputs[args["inputName"]]}
                elif kind=="SetInputSettings":self.inputs[args["inputName"]].update(args["inputSettings"])
                elif kind=="GetSceneCollectionList":out={"currentSceneCollectionName":self.collection}
                elif kind=="GetVideoSettings":out={"baseWidth":self.canvas[0],"baseHeight":self.canvas[1],"outputWidth":1920,"outputHeight":1080}
                elif kind=="GetSceneList":out={"scenes":[{"sceneName":n,"sceneUuid":n+"-uuid"} for n in self.scenes]}
                elif kind in ("GetSceneItemList","GetGroupSceneItemList"):
                    scene=args.get("sceneName") or args["sceneUuid"].removesuffix("-uuid")
                    out={"sceneItems":(self.groups if kind=="GetGroupSceneItemList" else self.scenes)[scene]}
                elif kind in ("GetSceneItemTransform","SetSceneItemTransform"):
                    scene=args.get("sceneName") or args["sceneUuid"].removesuffix("-uuid")
                    item=next(i for i in (self.scenes.get(scene) or self.groups[scene]) if i["sceneItemId"]==args["sceneItemId"])
                    if kind=="SetSceneItemTransform":item["sceneItemTransform"].update(args["sceneItemTransform"])
                    else:out={"sceneItemTransform":item["sceneItemTransform"]}
                else:ok=False
                ws.send(json.dumps({"op":7,"d":{"requestType":kind,"requestId":d["requestId"],"requestStatus":{"result":ok,"code":100 if ok else 600},"responseData":out}}))
        except Exception:pass
    def close(self):self.server.shutdown();self.thread.join(2)
    def writes(self):return [a for kind,a in self.calls if kind=="SetInputSettings"]

def wait_for(fn,seconds=4):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        if fn():return
        time.sleep(.02)
    raise AssertionError("Condition not reached")

class ObsTests(unittest.TestCase):
    def test_url_validation(self):
        for url in ("http://127.0.0.1:8787/overlay","http://127.0.0.1:8787/"):self.assertTrue(obs_sync.matching_url(url))
        for url in ("http://127.0.0.1:8787/overlay?preview=1","http://evil.test/overlay","http://127.0.0.1:8788/overlay","http://127.0.0.1:8787@evil.test/overlay","https://127.0.0.1:8787/overlay","http://127.0.0.1:8787/other"):self.assertFalse(obs_sync.matching_url(url))
    def test_protocol_auth_and_dimensions(self):
        obs=MockOBS("secret-test")
        try:
            client=obs_sync.Client(obs.port,"secret-test")
            try:
                cfg={**obs_sync.DEFAULT,"source":"Now Playing"}
                sources,ok,_=obs_sync.sync_once(client,cfg,500,118);self.assertTrue(ok)
                self.assertEqual({r["name"] for r in sources},{"Now Playing","Second copy"})
                self.assertEqual(obs.writes(),[{"inputName":"Now Playing","inputSettings":{"width":500,"height":118},"overlay":True}])
                self.assertEqual(obs.inputs["Now Playing"]["css"],"untouched")
                self.assertEqual(obs.inputs["Second copy"]["width"],200)
                self.assertEqual(obs.inputs["Other browser"]["width"],999)
                obs_sync.sync_once(client,cfg,500,118);self.assertEqual(len(obs.writes()),1)
                obs_sync.sync_once(client,{**cfg,"source":""},250,350);self.assertEqual(len(obs.writes()),3)
                self.assertEqual(obs.inputs["Second copy"]["height"],350)
                self.assertEqual(obs.inputs["Preview"]["width"],800)
                self.assertEqual(obs.inputs["Local file"]["width"],800)
                obs_sync.sync_once(client,cfg,100,100,still_current=lambda:False)
                self.assertEqual(len(obs.writes()),3)
            finally:client.close()
            self.assertEqual(obs.identifies[0]["d"]["eventSubscriptions"],0)
            self.assertNotIn("secret-test",json.dumps(obs.identifies))
        finally:obs.close()
    def test_worker_wakes_and_disabled(self):
        obs=MockOBS()
        try:
            with tempfile.TemporaryDirectory() as td:
                stop=threading.Event();size=[500,118]
                s=obs_sync.Synchroniser(Path(td)/"obs.json",lambda:tuple(size),stop)
                worker=threading.Thread(target=s.run,daemon=True);worker.start()
                try:
                    time.sleep(.08);self.assertEqual(obs.calls,[])
                    s.config({"enabled":True,"port":obs.port,"source":"Now Playing","quality":1})
                    wait_for(lambda:s.snapshot()["synced"]);self.assertEqual(len(obs.writes()),1)
                    size[:]=250,350;s.notify()
                    wait_for(lambda:s.snapshot()["synced"] and obs.inputs["Now Playing"]["height"]==350)
                    self.assertEqual(len(obs.writes()),2)
                    obs.inputs["Now Playing"]["width"]=200;s.notify()
                    wait_for(lambda:obs.inputs["Now Playing"]["width"]==250)
                    self.assertEqual(len(obs.writes()),3)
                    s.config({"enabled":False})
                    size[:]=450,100;s.notify()
                    wait_for(lambda:s.snapshot()["state"]=="disabled")
                    time.sleep(.1);self.assertEqual(len(obs.writes()),3)
                finally:stop.set();s.notify();worker.join(4)
        finally:obs.close()
    def test_reconnect(self):
        # An initial failed connection must not prevent a later successful retry.
        with tempfile.TemporaryDirectory() as td:
            obs=MockOBS();stop=threading.Event();attempts=[]
            s=obs_sync.Synchroniser(Path(td)/"obs.json",lambda:(500,118),stop)
            s.config({"enabled":True,"port":obs.port,"source":"Now Playing","quality":1})
            def factory(port,password):
                attempts.append(port)
                if len(attempts)==1:raise OSError("not started")
                return obs_sync.Client(port,password)
            worker=threading.Thread(target=s.run,args=(factory,),daemon=True);worker.start()
            try:
                wait_for(lambda:len(attempts)==1 and s.snapshot()["state"]=="waiting")
                s.notify();wait_for(lambda:s.snapshot()["synced"])
                self.assertEqual(len(attempts),2);self.assertEqual(len(obs.writes()),1)
            finally:stop.set();s.notify();worker.join(4);obs.close()
    def test_config_privacy(self):
        with tempfile.TemporaryDirectory() as td,patch.object(obs_sync,"seal",side_effect=lambda p:"ciphertext" if p else ""),patch.object(obs_sync,"unseal",side_effect=lambda p:"secret" if p else ""):
            path=Path(td)/"obs.json";s=obs_sync.Synchroniser(path,lambda:(640,144),threading.Event())
            r=s.config({"enabled":True,"port":4456,"password":"secret"})
            self.assertNotIn("secret",path.read_text());self.assertNotIn("secret",json.dumps(r))
            self.assertTrue(r["hasPassword"])
            self.assertEqual(obs_sync.load(path)[0]["password"],"secret")
            self.assertTrue(s.config({"source":"Now Playing","password":""})["hasPassword"])
            self.assertFalse(s.config({"clearPassword":True})["hasPassword"])
    def test_controller_notification_and_ws(self):
        with tempfile.TemporaryDirectory() as td,patch.object(app,"OBS_CONFIG",Path(td)/"obs.json"),patch.object(app,"DESIGN",Path(td)/"design.json"):
            c=app.Controller();b=bridge.Bridge("a"*64,c,port=0);b.start()
            try:
                with connect("ws://127.0.0.1:"+str(b.server.socket.getsockname()[1])) as ws:
                    ws.send(json.dumps({"type":"hello","version":1,"key":"a"*64}));ws.recv(timeout=2)
                    ws.send(json.dumps({"type":"obs_config","config":{"enabled":True,"port":4455,"source":"Now Playing"}}))
                    r=json.loads(ws.recv(timeout=2));self.assertTrue(r["ok"]);self.assertTrue(r["obs"]["config"]["enabled"])
                    ws.send(json.dumps({"type":"select_style","id":"template:sleeve"}))
                    r=json.loads(ws.recv(timeout=2));self.assertTrue(r["ok"]);self.assertEqual(r["obs"]["desired"],[r["width"],r["height"]]);self.assertTrue(c.obs.wake.is_set())
                    self.assertNotIn("password",json.dumps(c.public()))
            finally:b.stop()
if __name__=="__main__":unittest.main()
