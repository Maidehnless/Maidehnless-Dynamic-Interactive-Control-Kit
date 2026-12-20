import tempfile, unittest, json, urllib.request, urllib.error, importlib.util, importlib.machinery
from pathlib import Path
from unittest.mock import patch
import design, settings
loader=importlib.machinery.SourceFileLoader("app","app.pyw")
spec=importlib.util.spec_from_loader(loader.name,loader)
app=importlib.util.module_from_spec(spec);loader.exec_module(app)
class DesignTests(unittest.TestCase):
    def test_default(self):
        cfg={**settings.DEFAULT,"width":786,"height":160}
        d=design.default(cfg);self.assertEqual(design.validate(d),d)
        self.assertEqual(d["width"],786);self.assertFalse(any(l["type"] in ("spotify","album") for l in d["layers"]));self.assertEqual(d["preview"]["width"],2560)
    def test_legacy_migration_and_geometry(self):
        d=design.default(settings.DEFAULT)
        d["layers"].extend([design.layer("old-spotify","spotify",0,0,100,20),design.layer("hidden","album",0,0,10,10,visible=False)])
        d["layers"][1]["h"]=20
        d["layers"][2]["h"]=200
        d["layers"][2]["padding"]=3
        d["layers"][2]["border"]=2
        cleaned=design.validate(d)
        self.assertEqual(len(cleaned["layers"]),4)
        self.assertEqual(cleaned["layers"][1]["h"],cleaned["layers"][1]["w"])
        self.assertEqual(cleaned["layers"][2]["h"],cleaned["layers"][2]["size"]+10)
        d["preview"]={"width":3840,"height":2160,"x":120,"y":60,"grid":True}
        self.assertEqual(design.validate(d)["preview"],d["preview"])
    def test_validation(self):
        d=design.default(settings.DEFAULT);d["layers"][1]["id"]=d["layers"][0]["id"]
        with self.assertRaises(ValueError):design.validate(d)
        d=design.default(settings.DEFAULT);d["layers"][1]["size"]=301
        with self.assertRaises(ValueError):design.validate(d)
    def test_api(self):
        with tempfile.TemporaryDirectory() as td,patch.object(app,"DESIGN",Path(td)/"design.json"),patch.object(app,"SETTINGS",Path(td)/"settings.json"):
            c=app.Controller();server=app.serve(c)
            try:
                url="http://127.0.0.1:8787"
                d=c.design.copy();d["width"]=900
                def req(path,origin):
                    return urllib.request.urlopen(urllib.request.Request(url+path,data=json.dumps(d).encode(),headers={"Content-Type":"application/json","Origin":origin},method="POST"))
                with self.assertRaises(urllib.error.HTTPError) as ctx:req("/api/design","http://evil.example")
                self.assertEqual(ctx.exception.code,403)
                with req("/api/design/validate",url) as r:self.assertEqual(json.load(r)["width"],900)
                self.assertNotEqual(c.design["width"],900)
                with req("/api/design",url) as r:self.assertEqual(json.load(r)["width"],900)
                self.assertEqual(app.Controller().design["width"],900)
                with urllib.request.urlopen(url+"/editor/geometry.js") as r:self.assertIn(b"scaleGroup",r.read())
                with urllib.request.urlopen(url+"/api/now-playing?preview=1") as r:
                    data=json.load(r);self.assertEqual(data["design"]["width"],900);self.assertEqual(data["track"]["album"],"The Cafe Sessions")
                c.config({"requests_enabled":True});self.assertTrue(c.cfg["requests_enabled"]);self.assertEqual(c.design["width"],900)
            finally:server.shutdown();server.server_close()
if __name__=="__main__":unittest.main()
