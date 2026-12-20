import unittest,tempfile,json,hashlib,importlib.util,importlib.machinery,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
import design,settings,presets,saved_presets
loader=importlib.machinery.SourceFileLoader("app","app.pyw")
spec=importlib.util.spec_from_loader(loader.name,loader);app=importlib.util.module_from_spec(spec);loader.exec_module(app)
class PresetTests(unittest.TestCase):
    def test_metrics(self):
        p=presets.validate({"id":"amber"})
        old=presets.metrics(p)
        p["showArt"]=False
        self.assertEqual(presets.metrics(p)["width"],old["width"]-p["artSize"]-p["gap"])
        p["collapseArt"]=False
        self.assertEqual(presets.metrics(p)["width"],old["width"])
        p["titleSize"]+=20
        self.assertGreater(presets.metrics(p)["height"],old["height"])
    def test_saved(self):
        catalog=Path("overlay/catalog.json")
        before=hashlib.sha256(catalog.read_bytes()).digest()
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)
            d=design.default(settings.DEFAULT);d.update(mode="preset",preset=presets.validate({"id":"amber"}))
            first=saved_presets.create(folder,"My Amber",d);d["preset"]["bgA"]="#ffffff"
            second=saved_presets.create(folder,"My Amber",d)
            self.assertNotEqual(first["id"],second["id"])
            self.assertNotEqual(saved_presets.read(folder,first["id"])["design"]["preset"]["bgA"],"#ffffff")
            self.assertEqual(len(saved_presets.listing(folder)),2)
        self.assertEqual(hashlib.sha256(catalog.read_bytes()).digest(),before)
if __name__=="__main__":unittest.main()
