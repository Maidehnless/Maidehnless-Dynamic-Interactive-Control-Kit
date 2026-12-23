"""Durable redemption ledger, at-most-once dispatch, no automatic replay."""
import json
import re
import sqlite3
import threading
from request_input import classify_request
from diagnostics import log

def result(status,message,**kwargs):
    return dict(status=status,message=message,**kwargs)

class Requests:
    def __init__(self,path,bridge,controller):
        self.path=path; self.bridge=bridge; self.c=controller
        self.lock=threading.Lock()
        with self.db() as con:
            con.execute("CREATE TABLE IF NOT EXISTS requests (id TEXT PRIMARY KEY, viewer TEXT, input TEXT, result TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)")
            con.execute("UPDATE requests SET result=? WHERE json_extract(result,'$.status')='pending'",(json.dumps(result("uncertain","Bridge restarted during request; check the Spotify queue manually.")),))
    def db(self):
        return sqlite3.connect(self.path,timeout=5)
    def record(self,id,viewer,query,reply):
        with self.db() as con:
            con.execute("INSERT INTO requests(id,viewer,input,result) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET result=excluded.result",(id,viewer,query,json.dumps(reply)))
    def find(self,id):
        with self.db() as con:
            row=con.execute("SELECT result FROM requests WHERE id=?",(id,)).fetchone()
        return json.loads(row[0]) if row else None
    def recent(self):
        with self.db() as con:
            rows=con.execute("SELECT id,viewer,input,result,created FROM requests ORDER BY rowid DESC LIMIT 20").fetchall()
        return [dict(id=i,viewer=v,input=q,created=t,**json.loads(r)) for i,v,q,r,t in rows]
    def submit(self,data):
        if not isinstance(data,dict): return result("rejected","Invalid request.")
        id=data.get("redemption_id"); query=data.get("input"); viewer=data.get("viewer","viewer")
        if not isinstance(id,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",id):
            return result("rejected","A unique redemption ID is required.")
        if not isinstance(query,str) or not isinstance(viewer,str):
            return result("rejected","Invalid request input.")
        viewer=viewer.strip()[:80]; query=query.strip()
        # Only one queue operation at a time; a dedicated blocking Streamer.bot queue is recommended.
        if not self.lock.acquire(blocking=False):
            old=self.find(id)
            if old:
                log.info("SR id=%s duplicate status=%s",id,old.get("status")); return {**old,"duplicate":True}
            log.warning("SR id=%s busy",id)
            return result("uncertain","Another request is processing; check the reward queue before retrying.")
        try:
            old=self.find(id)
            if old:
                log.info("SR id=%s duplicate status=%s",id,old.get("status")); return {**old,"duplicate":True}
            try: kind,value=classify_request(query)
            except ValueError as e:
                log.info("SR id=%s invalid input",id)
                reply=result("rejected",str(e))
            else:
                if not self.c.cfg.get("requests_enabled",False):
                    log.info("SR id=%s disabled",id)
                    reply=result("rejected","Song requests are disabled in Spotify.")
                else:
                    self.record(id,viewer,query,result("pending","Waiting for Spotify."))
                    reply=self.bridge.request_song(id,kind,value)
            self.record(id,viewer,query,reply)
            return reply
        finally: self.lock.release()
