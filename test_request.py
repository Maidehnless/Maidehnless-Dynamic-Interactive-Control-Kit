import json, os, uuid, urllib.request
from pathlib import Path

def main():
    key=(Path(os.environ["LOCALAPPDATA"])/"IntrovertCafeSpotify"/"request-key.txt").read_text().strip()
    print("This test will really add a song to your Spotify queue if accepted.")
    query=input("Spotify song link or search: ").strip()
    if not query: raise SystemExit()
    data=json.dumps({"redemption_id":"test-"+uuid.uuid4().hex,"viewer":"Local test","input":query}).encode()
    req=urllib.request.Request("http://127.0.0.1:8787/api/song-request",data=data,headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=25) as r: reply=json.load(r)
        diagnostic=reply.pop("search_diagnostic",None)
        print(json.dumps(reply,indent=2))
        if diagnostic:
            print("\n=== Search diagnostic (field names and types only) ===\n"+diagnostic)
            path=Path(__file__).resolve().parent/"Search-Diagnostic.txt"
            path.write_text(diagnostic,encoding="utf-8")
            print("\nSaved:",path)
    except Exception as e: print("Request not confirmed. Check Spotify queue before retrying:",e)

if __name__=="__main__": main()
