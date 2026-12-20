import unittest
import obs_sync,protocol,presets,styles,settings
from test_core import app,RAW
from test_obs_sync import MockOBS
from test_obs_placement import item,transform
from obs_placement import PlacementManager,centre
class ReleaseTests(unittest.TestCase):
    def test_protocol(self):
        self.assertFalse(protocol.parse("dick://start"));self.assertTrue(protocol.parse("dick://start-obs/"))
        for uri in ("dick://stop","dick://start?cmd=abc","dick://start --stop","https://example.com"):
            with self.assertRaises(ValueError):protocol.parse(uri)
    def test_metadata(self):
        c=app.Controller();c.cfg=settings.DEFAULT.copy()
        import bridge
        full=bridge.normalize_track(RAW);c.update_spicetify(full)
        c.update_spicetify({**full,"artists":"A","cover":""})
        self.assertEqual(c.current()[0]["artists"],"A, B")
        self.assertEqual(c.current()[0]["cover"],full["cover"])
        c.cfg["use_fallback"]=True;c.disconnect_spicetify()
        c.update_fallback({**full,"id":"windows:Coffee|A","artists":"A","playing":False})
        self.assertEqual(c.current()[0]["artists"],"A, B")
        self.assertEqual(c.current()[0]["id"],full["id"])
        self.assertFalse(c.current()[0]["playing"])
    def test_templates(self):
        self.assertEqual(len(presets.CATALOG),19)
        for t in presets.CATALOG:
            self.assertEqual(t["values"]["overflow"],"marquee")
            self.assertEqual(presets.validate(t["values"]),t["values"])
        self.assertTrue(presets.BY_ID["record"]["values"]["spinArt"])
        self.assertFalse(presets.validate({"id":"record"})["spinArt"])
        self.assertEqual(presets.validate({"id":"amber","overflow":"clip"})["overflow"],"clip")
    def test_density(self):
        obs=MockOBS();obs.inputs["Now Playing"].update(width=540,height=122)
        first=item(1,transform(0,1318));obs.scenes={"Gaming":[first]}
        client=obs_sync.Client(obs.port,"");mgr=PlacementManager()
        cfg={**obs_sync.DEFAULT,"source":"Now Playing","quality":2}
        try:
            _,ok,_=obs_sync.sync_once(client,cfg,540,122,placement=mgr);self.assertTrue(ok)
            self.assertEqual(obs.inputs["Now Playing"]["width"],1080)
            self.assertTrue(obs.inputs["Now Playing"]["url"].endswith("?density=2"))
            self.assertEqual(first["sceneItemTransform"]["scaleX"],.5)
            self.assertEqual(centre(first["sceneItemTransform"],(1080,244)),(270,1379))
            _,ok,_=obs_sync.sync_once(client,cfg,540,400,placement=mgr);self.assertTrue(ok)
            self.assertEqual(centre(first["sceneItemTransform"],(1080,800)),(270,1240))
            _,ok,_=obs_sync.sync_once(client,{**cfg,"quality":1},540,122,placement=mgr);self.assertTrue(ok)
            self.assertEqual(first["sceneItemTransform"]["scaleX"],1)
            self.assertEqual(centre(first["sceneItemTransform"],(540,122)),(270,1379))
            first["sceneItemLocked"]=True
            _,ok,message=obs_sync.sync_once(client,cfg,540,122,placement=mgr)
            self.assertTrue(ok);self.assertEqual(obs.inputs["Now Playing"]["width"],1080)
            self.assertEqual(first["sceneItemTransform"]["scaleX"],.5)
            self.assertTrue(first["sceneItemLocked"])
            self.assertEqual(centre(first["sceneItemTransform"],(1080,244)),(270,1379))
            first["sceneItemTransform"]["cropLeft"]=1
            _,ok,message=obs_sync.sync_once(client,{**cfg,"quality":4},540,122,placement=mgr)
            self.assertFalse(ok);self.assertIn("cropped",message.lower())
            self.assertEqual(obs.inputs["Now Playing"]["width"],1080)
        finally:client.close();obs.close()
    def test_group_and_locked(self):
        obs=MockOBS();obs.inputs["Now Playing"].update(width=220,height=52)
        child=item(3,transform(12,24));child["sceneItemLocked"]=True
        group=item(1,transform(50,500));group.update(sourceName="Overlay group",isGroup=True)
        obs.scenes={"Gaming":[group]};obs.groups={"Overlay group":[child]}
        client=obs_sync.Client(obs.port,"")
        try:
            _,ok,message=obs_sync.sync_once(client,{**obs_sync.DEFAULT,"source":"Now Playing","quality":4},220,52)
            self.assertTrue(ok,message)
            self.assertEqual(obs.inputs["Now Playing"]["width"],880)
            self.assertEqual(obs.inputs["Now Playing"]["height"],208)
            t=child["sceneItemTransform"]
            self.assertEqual((t["scaleX"],t["scaleY"],t["positionX"],t["positionY"]),(.25,.25,12,24))
            self.assertTrue(child["sceneItemLocked"])
            self.assertEqual(group["sceneItemTransform"]["positionX"],50)
        finally:client.close();obs.close()
if __name__=="__main__":unittest.main()
