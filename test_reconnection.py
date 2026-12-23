"""Regression coverage for background timer delays and safe request recovery."""
import json
import queue
import threading
import time
import unittest
from unittest.mock import patch
from websockets.sync.client import connect
from websockets.exceptions import ConnectionClosed
import bridge
from test_core import app, RAW, URI


class ReconnectionTests(unittest.TestCase):
    def setUp(self):
        self.c = app.Controller()
        self.c.cfg = app.DEFAULT.copy()
        self.c.cfg["requests_enabled"] = True
        self.b = bridge.Bridge("a"*64, self.c, port=0)
        self.b.start()
        self.url = "ws://127.0.0.1:" + str(self.b.server.socket.getsockname()[1])

    def tearDown(self):
        self.b.stop()

    def pair(self, capable=True):
        ws = connect(self.url)
        ws.send(json.dumps(dict(type="hello", version=1, key="a"*64,
                                song_requests=capable, release="1.0.5")))
        self.assertEqual(json.loads(ws.recv(timeout=2))["heartbeat_timeout_ms"], 90000)
        return ws

    def async_request(self, rid):
        out = queue.Queue()
        t = threading.Thread(target=lambda: out.put(self.b.request_song(rid, "track", URI.split(":")[-1])))
        t.start()
        return t, out

    def test_slow_metadata_does_not_disconnect(self):
        self.assertEqual(bridge.HEARTBEAT_TIMEOUT, 90)
        self.assertEqual(bridge.FRESH_SECONDS, 12)
        with self.pair() as ws, patch.object(bridge, "FRESH_SECONDS", .05):
            ws.send(json.dumps(dict(type="snapshot", track=RAW)))
            self.assertEqual(json.loads(ws.recv(timeout=2))["type"], "ack")
            time.sleep(.1)
            ws.send('{"type":"heartbeat"}')
            self.assertEqual(json.loads(ws.recv(timeout=2))["type"], "heartbeat_ack")
            self.assertIsNone(self.c.current()[0]) # heartbeat does not refresh stale media
            self.assertTrue(self.b.health()["request_capable"])
            self.assertEqual(self.b.health()["extension_release"], "1.0.5")

    def test_wait_for_reconnect_then_dispatch_once(self):
        with patch.object(bridge, "RECONNECT_WAIT", 1):
            t, out = self.async_request("awaiting")
            time.sleep(.05)
            self.assertTrue(t.is_alive())
            with self.pair() as ws:
                msg = json.loads(ws.recv(timeout=2))
                self.assertEqual(msg["id"], "awaiting")
                self.assertGreater(msg["expires_at_ms"], time.time()*1000)
                ws.send(json.dumps(dict(type="song_result", id=msg["id"], status="queued", uri=URI)))
                self.assertEqual(out.get(timeout=2)["status"], "queued")
                with self.assertRaises(TimeoutError): ws.recv(timeout=.1)
            t.join(2)

    def test_disconnect_after_dispatch_no_replay(self):
        with self.pair() as ws:
            t, out = self.async_request("sent")
            self.assertEqual(json.loads(ws.recv(timeout=2))["id"], "sent")
        self.assertEqual(out.get(timeout=2)["status"], "uncertain")
        t.join(2)
        with self.pair() as ws:
            with self.assertRaises(TimeoutError): ws.recv(timeout=.1)

    def test_distinct_failure_messages_and_disable_during_wait(self):
        with patch.object(bridge, "RECONNECT_WAIT", .1):
            self.assertIn("disconnected", self.b.request_song("offline", "track", "x")["message"])
            with self.pair(False):
                self.assertIn("does not support", self.b.request_song("legacy", "track", "x")["message"])
            t, out = self.async_request("disabled")
            time.sleep(.03)
            self.c.cfg["requests_enabled"] = False
            with self.pair() as ws:
                self.assertIn("disabled", out.get(timeout=2)["message"])
                with self.assertRaises(TimeoutError): ws.recv(timeout=.1)
            t.join(2)

    def test_actual_heartbeat_timeout_releases_session(self):
        # Scaled idle threshold tests the same recv loop without a 90s sleep.
        with patch.object(bridge, "HEARTBEAT_TIMEOUT", .15):
            with connect(self.url) as ws:
                ws.send(json.dumps(dict(type="hello",version=1,key="a"*64,song_requests=True)))
                ws.recv(timeout=2)
                with self.assertRaises(ConnectionClosed): ws.recv(timeout=2)
                self.assertFalse(self.b.health()["extension_connected"])


if __name__ == "__main__":
    unittest.main()
