import unittest, math
from obs_placement import PlacementManager, centre,target_position,geometry
from obs_sync import Client,DEFAULT,sync_once
from test_obs_sync import MockOBS

def transform(x=0,y=0,scaleX=1,scaleY=1,alignment=5,rotation=0,**kw):
    return {"positionX":x,"positionY":y,"scaleX":scaleX,"scaleY":scaleY,"alignment":alignment,"rotation":rotation,
            "boundsType":"OBS_BOUNDS_NONE","cropLeft":0,"cropRight":0,"cropTop":0,"cropBottom":0,**kw}
def item(id,t,locked=False,name="Now Playing"):
    return {"sceneItemId":id,"sceneItemLocked":locked,"sourceName":name,"sourceUuid":name+"-uuid","isGroup":False,"sceneItemTransform":t}

class PlacementTests(unittest.TestCase):
    def test_requested_example(self):
        t=transform(0,1318)
        self.assertEqual(centre(t,(540,122)),(270,1379))
        p,oversized=target_position(t,(540,400),centre(t,(540,122)),(2560,1440))
        self.assertEqual(p,(0,1040));self.assertFalse(oversized)
        self.assertEqual(centre({**t,"positionX":p[0],"positionY":p[1]},(540,400)),(270,1240))
    def test_alignments_scaled_rotation_and_oversize(self):
        for align in (0,1,2,4,5,6,8,9,10):
            t=transform(1900,1000,scaleX=.7,scaleY=1.25,alignment=align,rotation=33)
            p,oversized=target_position(t,(600,350),centre(t,(350,100)),(1920,1080))
            u={**t,"positionX":p[0],"positionY":p[1]}
            c=centre(u,(600,350));_,half=geometry(u,(600,350))
            self.assertFalse(oversized)
            for axis,limit in enumerate((1920,1080)):
                self.assertGreaterEqual(c[axis]-half[axis],-.001)
                self.assertLessEqual(c[axis]+half[axis],limit+.001)
        t=transform(0,0,scaleX=3)
        p,oversized=target_position(t,(1000,150),(20,20),(2560,1440))
        self.assertTrue(oversized);self.assertEqual(p,(-220,0))
    def test_unsupported_geometry(self):
        for d in ({"cropLeft":2},{"boundsType":"OBS_BOUNDS_SCALE_INNER"},{"scaleX":-1},{"scaleY":0}):
            with self.assertRaises(ValueError):geometry({**transform(),**d},(540,122))
    def test_real_protocol_multiple_scenes_restore_and_manual_edit(self):
        obs=MockOBS();obs.inputs["Now Playing"].update(width=540,height=122)
        first=item(3,transform(0,1318))
        second=item(7,transform(2300,600,scaleX=.5,scaleY=.5,alignment=0))
        locked=item(9,transform(0,1300),True)
        cropped=item(10,transform(0,1300,cropLeft=1))
        unrelated=item(12,transform(600,800),name="Other browser")
        obs.scenes={"Gaming":[first,locked,unrelated],"Just chatting":[second,cropped]}
        client=Client(obs.port,"");mgr=PlacementManager();cfg={**DEFAULT,"source":"Now Playing"}
        try:
            _,ok,message=sync_once(client,cfg,540,400,placement=mgr)
            self.assertTrue(ok);self.assertIn("2 placements skipped",message)
            self.assertEqual(first["sceneItemTransform"]["positionY"],1040)
            self.assertEqual(second["sceneItemTransform"]["positionX"],2300)
            self.assertEqual(locked["sceneItemTransform"]["positionY"],1300)
            self.assertEqual(cropped["sceneItemTransform"]["positionY"],1300)
            self.assertEqual(unrelated["sceneItemTransform"]["positionY"],800)
            writes=[d for k,d in obs.calls if k=="SetSceneItemTransform"]
            self.assertEqual(len(writes),2);self.assertEqual(set(writes[0]["sceneItemTransform"]),{"positionX","positionY"})
            self.assertEqual(first["sceneItemTransform"]["scaleX"],1)
            # Same size should never interfere with manual placement.
            first["sceneItemTransform"]["positionY"]=900
            count=len(obs.calls)
            sync_once(client,cfg,540,400,placement=mgr)
            self.assertFalse(any(k=="SetSceneItemTransform" for k,_ in obs.calls[count:]))
            first["sceneItemTransform"]["positionY"]=1040 # return to remembered auto-placement for restore
            sync_once(client,cfg,540,122,placement=mgr)
            self.assertEqual(first["sceneItemTransform"]["positionY"],1318)
            # A deliberate move becomes the new preferred centre.
            first["sceneItemTransform"]["positionY"]=500
            sync_once(client,cfg,540,400,placement=mgr)
            self.assertEqual(first["sceneItemTransform"]["positionY"],361)
            sync_once(client,cfg,540,122,placement=mgr)
            self.assertEqual(first["sceneItemTransform"]["positionY"],500)
            cfg["keepPosition"]=False
            sync_once(client,cfg,540,400,placement=mgr)
            self.assertEqual(first["sceneItemTransform"]["positionY"],500)
        finally:client.close();obs.close()
    def test_interrupted_resize_keeps_preferred_and_manual_edit_wins(self):
        obs=MockOBS();scene=item(1,transform(0,1318));obs.scenes={"Gaming":[scene]}
        client=Client(obs.port,"");m=PlacementManager()
        try:
            snapshot=m.capture(client,"Now Playing",(540,122),(540,400))
            m.remember_resize(snapshot)
            self.assertEqual(m.apply(client,snapshot,lambda:False),(0,1,0))
            # The first dimension update succeeded, but another style arrived.
            second=m.capture(client,"Now Playing",(540,400),(540,200))
            self.assertEqual(second["plans"][0]["preferred"],(270,1379))
            scene["sceneItemTransform"]["positionY"]=100
            self.assertEqual(m.apply(client,second),(0,1,0))
            self.assertEqual(scene["sceneItemTransform"]["positionY"],100)
        finally:client.close();obs.close()
    def test_collection_change_precaution(self):
        obs=MockOBS();obs.scenes={"Gaming":[item(1,transform(0,1318))]}
        client=Client(obs.port,"");m=PlacementManager()
        try:
            snapshot=m.capture(client,"Now Playing",(540,122),(540,400))
            obs.collection="Collection Two"
            self.assertEqual(m.apply(client,snapshot),(0,1,0))
            self.assertFalse(any(k=="SetSceneItemTransform" for k,_ in obs.calls))
        finally:client.close();obs.close()
if __name__=="__main__":unittest.main()
