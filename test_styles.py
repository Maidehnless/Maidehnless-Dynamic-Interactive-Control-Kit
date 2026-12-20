import unittest,tempfile,json,hashlib,importlib.util,importlib.machinery,urllib.request,urllib.error,shutil
from pathlib import Path
from unittest.mock import patch
from websockets.sync.client import connect
import design,settings,presets,styles,bridge,save_dialog
loader=importlib.machinery.SourceFileLoader("app","app.pyw")
spec=importlib.util.spec_from_loader(loader.name,loader);app=importlib.util.module_from_spec(spec);loader.exec_module(app)
class StyleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"styles";shutil.copytree("styles/templates",self.root/"templates")
        self.addCleanup(patch.stopall)
        for k,v in {"STYLE_DIR":self.root,"DESIGN":self.root/"active.json","SETTINGS":self.root/"settings.json"}.items():patch.object(app,k,v).start()
    def test_files(self):
        files={p:p.read_bytes() for p in (self.root/"templates").glob("*.json")}
        d=styles.template(self.root,"espresso");self.assertEqual(d["styleId"],"template:espresso")
        d["preset"]["bgA"]="#ffffff";saved=styles.write(self.root,"My café",d)
        self.assertEqual(saved["styleId"],"custom:My café")
        self.assertEqual(styles.read(self.root,saved["styleId"])["preset"]["bgA"],"#ffffff")
        with self.assertRaises(ValueError):styles.write(self.root,"MY CAFÉ",d)
        with self.assertRaises(ValueError):styles.read(self.root,"custom:../espresso")
        self.assertEqual(len(styles.listing(self.root)["templates"]),19)
        self.assertEqual(files,{p:p.read_bytes() for p in files})
    def test_confirmed_replace(self):
        d=styles.template(self.root,"record")
        original=styles.write(self.root,"My Disc",d)
        target=self.root/"custom"/"My Disc.json";before=target.read_bytes()
        d["preset"].update(spinArt=True,spinSpeed=33,transitionIn="glitch",bgA="#ffffff")
        with self.assertRaises(ValueError):styles.write(self.root,"MY DISC",d)
        self.assertEqual(target.read_bytes(),before)
        with patch.object(styles.os,"replace",side_effect=OSError("simulated write failure")):
            with self.assertRaises(OSError):styles.write(self.root,"My Disc",d,replace=True)
        self.assertEqual(target.read_bytes(),before)
        saved=styles.write(self.root,"MY DISC",d,replace=True)
        self.assertEqual(saved["styleId"],original["styleId"])
        self.assertEqual(styles.read(self.root,saved["styleId"])["preset"],d["preset"])
        self.assertEqual(len(styles.listing(self.root)["custom"]),1)
        self.assertTrue(styles.template(self.root,"record")["preset"]["bgA"]!="#ffffff")
    def test_save_dialog_confirmation(self):
        d=styles.template(self.root,"record");styles.write(self.root,"My Disc",d)
        folder=self.root/"custom";path=folder/"My Disc.json"
        with patch.object(save_dialog.filedialog,"asksaveasfilename",side_effect=[str(path),""]),patch.object(save_dialog.messagebox,"askyesno",return_value=False) as ask:
            self.assertIsNone(save_dialog.choose(None,folder,"My Disc"));ask.assert_called_once()
        with patch.object(save_dialog.filedialog,"asksaveasfilename",return_value=str(folder/"MY DISC.json")),patch.object(save_dialog.messagebox,"askyesno",return_value=True) as ask:
            self.assertEqual(save_dialog.choose(None,folder,"My Disc"),{"path":str(path),"replace":True});ask.assert_called_once()
    def test_migrate(self):
        old=self.root/"old";old.mkdir()
        d=styles.template(self.root,"amber");d["styleId"]="";d["presetName"]="Old"
        (old/"123.json").write_text(json.dumps({"name":"Old","design":d}))
        active=styles.migrate(self.root,old,d)
        self.assertEqual(active["styleId"],"custom:Old")
        styles.migrate(self.root,old,active)
        self.assertEqual(len(styles.listing(self.root)["custom"]),1)
        self.assertTrue((old/"123.json").exists())
    def test_api_and_websocket(self):
        c=app.Controller();s=app.serve(c);b=bridge.Bridge("a"*64,c,port=0);b.start()
        try:
            url="http://127.0.0.1:8787"
            def post(doc,origin=url):
                return urllib.request.urlopen(urllib.request.Request(url+"/api/styles/save",data=json.dumps(doc).encode(),headers={"Content-Type":"application/json","Origin":origin},method="POST"))
            v=styles.template(self.root,"neon")
            with self.assertRaises(urllib.error.HTTPError):post({"design":v},"http://evil.example")
            with patch.object(styles,"choose_file",return_value=None):
                with post({"design":v}) as r:self.assertTrue(json.load(r)["cancelled"])
            with patch.object(styles,"choose_file",return_value=("My Neon",False)):
                with post({"design":v}) as r:self.assertEqual(json.load(r)["name"],"My Neon")
            v["preset"]["spinArt"]=True;v["preset"]["transitionChange"]="blur"
            with patch.object(styles,"choose_file",return_value=("My Neon",True)):
                with post({"design":v}) as r:
                    result=json.load(r);self.assertTrue(result["design"]["preset"]["spinArt"]);self.assertEqual(result["design"]["preset"]["transitionChange"],"blur")
            with urllib.request.urlopen(url+"/api/styles") as r:self.assertEqual(json.load(r)["active"],"custom:My Neon")
            with connect("ws://127.0.0.1:"+str(b.server.socket.getsockname()[1])) as ws:
                ws.send(json.dumps(dict(type="hello",version=1,key="a"*64)));ws.recv(timeout=2)
                ws.send(json.dumps(dict(type="styles")));self.assertEqual(json.loads(ws.recv(timeout=2))["active"],"custom:My Neon")
                ws.send(json.dumps(dict(type="select_style",id="template:amber")));self.assertEqual(json.loads(ws.recv(timeout=2))["active"],"template:amber")
                ws.send(json.dumps(dict(type="select_style",id="custom:My Neon")));self.assertEqual(json.loads(ws.recv(timeout=2))["active"],"custom:My Neon")
                ws.send(json.dumps(dict(type="select_style",id="custom:../bad")));self.assertFalse(json.loads(ws.recv(timeout=2))["ok"])
            self.assertEqual(app.Controller().design["styleId"],"custom:My Neon")
        finally:b.stop();s.shutdown();s.server_close()
if __name__=="__main__":unittest.main()
