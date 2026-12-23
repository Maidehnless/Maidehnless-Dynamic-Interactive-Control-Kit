import base64, gzip, importlib.util, json, os, subprocess, sys, tempfile, time, unittest, shutil, urllib.request
from pathlib import Path
from unittest.mock import patch
from test_core import app
from websockets.sync.client import connect

class PortableTests(unittest.TestCase):
    def test_defaults_and_preservation(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);style=root/"styles";shutil.copytree("styles/templates",style/"templates")
            data=root/"data";data.mkdir()
            with patch.multiple(app, DATA=data,SETTINGS=root/"settings.json",DESIGN=root/"design.json",OBS_CONFIG=root/"obs-sync.json",STYLE_DIR=style):
                app.initialize_configuration()
                self.assertTrue(app.SETTINGS.exists());self.assertTrue(app.DESIGN.exists());self.assertTrue(app.OBS_CONFIG.exists())
                self.assertEqual(json.loads(app.OBS_CONFIG.read_text())["quality"],2)
                app.SETTINGS.write_text('{"requests_enabled":true}')
                app.OBS_CONFIG.write_text('{"enabled":true,"quality":4,"protectedPassword":""}')
                custom=style/"custom"/"My banner.json";custom.write_text('custom content')
                files=[app.SETTINGS,app.DESIGN,app.OBS_CONFIG,custom,style/".migration-v051"]
                before=[p.read_bytes() for p in files]
                app.initialize_configuration()
                self.assertEqual(before,[p.read_bytes() for p in files])
                self.assertTrue(app.load_settings()["requests_enabled"])
                self.assertTrue(app.load_settings()["hide_paused"])
    def test_import_paths(self):
        p=Path("StreamerBot-Setup/generate_import.py")
        spec=importlib.util.spec_from_file_location("gen",p);gen=importlib.util.module_from_spec(spec);spec.loader.exec_module(gen)
        source=gen.TEMPLATE.read_text();doc=gen.decode(source)
        self.assertEqual(len(doc["data"]["actions"]),7);self.assertEqual(len(doc["data"]["commands"]),4)
        a=next(a for a in doc["data"]["actions"] if a["name"]=="SR Bridge Fix")
        c=next(c for c in doc["data"]["commands"] if c["command"]=="?sr_fix")
        self.assertEqual(a["triggers"][0]["commandId"],c["id"]);self.assertEqual(a["queue"],doc["data"]["queues"][0]["id"])
        self.assertFalse(c["enabled"]);self.assertEqual(c["globalCooldown"],90);self.assertEqual(c["permittedGroups"],["Moderators"])
        self.assertEqual(a["subActions"][0]["arguments"],'"DICK_INSTALL_DIRECTORY\\Restart Bridge.vbs"')
        gen.adapt(doc,r"C:\Stream Tools\Streamer.bot",r"D:\Windows\Microsoft.NET\Framework64\v4.0.30319",r"E:\My DICK's folder",r"D:\Windows")
        sub=a["subActions"][0]
        self.assertEqual(sub["command"],r"D:\Windows\System32\wscript.exe")
        self.assertEqual(sub["workingDir"],r"E:\My DICK's folder")
        self.assertEqual(sub["arguments"],'"'+r"E:\My DICK's folder\Restart Bridge.vbs"+'"')
        self.assertEqual(gen.decode(gen.encode(doc)),doc)
        self.assertEqual(gen.TEMPLATE.read_text(),source)
    def test_actual_startup(self):
        # Invoke the entry point (not merely Controller) so startup-only bugs cannot escape tests.
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"program"
            shutil.copytree(Path.cwd(),root,ignore=shutil.ignore_patterns("__pycache__",".venv",".git","settings.json","design.json","obs-sync.json",".migration-v051"))
            env={**os.environ,"LOCALAPPDATA":str(Path(t)/"local")}
            child=subprocess.Popen([sys.executable,str(root/"app.pyw")],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            try:
                for _ in range(80):
                    if child.poll() is not None:self.fail(child.communicate()[1].decode(errors="replace"))
                    try:
                        with urllib.request.urlopen("http://127.0.0.1:8787/api/now-playing",timeout=.4) as r:self.assertEqual(r.status,200);break
                    except OSError:time.sleep(.1)
                else:self.fail("HTTP did not start")
                data=Path(env["LOCALAPPDATA"])/"IntrovertCafeSpotify"
                key=(data/"bridge-key.txt").read_text()
                with connect("ws://127.0.0.1:8788",open_timeout=3) as ws:
                    ws.send(json.dumps(dict(type="hello",version=1,key=key,song_requests=True)))
                    self.assertEqual(json.loads(ws.recv(timeout=2))["type"],"ready")
                    req=urllib.request.Request("http://127.0.0.1:8787/api/health",headers={"Authorization":"Bearer "+(data/"request-key.txt").read_text()})
                    with urllib.request.urlopen(req,timeout=2) as response:self.assertTrue(json.load(response)["request_capable"])
                    ws.send(json.dumps({"type":"shutdown"}))
                    self.assertEqual(json.loads(ws.recv(timeout=2))["type"],"shutdown_ack")
                self.assertEqual(child.wait(timeout=10),0)
                for name in ("settings.json","design.json","obs-sync.json"):self.assertTrue((root/name).is_file())
            finally:
                if child.poll() is None: child.terminate();child.wait(timeout=5)
                if child.stderr:child.stderr.close()
