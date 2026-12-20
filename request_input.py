"""Validate input without fetching or opening URL links."""
import urllib.parse
import re
def classify_request(value):
    value=value.strip()
    if not value or len(value)>300: raise ValueError("Enter a track link or song search (1–300 characters).")
    if value.lower().startswith("spotify:"):
        m=re.fullmatch(r"spotify:track:([A-Za-z0-9]{22})",value)
        if not m: raise ValueError("Only Spotify tracks are accepted.")
        return "track",m[1]
    # Ordinary searches may contain colons, e.g. a song title.
    if re.match(r"(?i)^(?:[a-z][a-z0-9+.-]*://|open\.spotify\.com/|www\.|spotify\.link/)",value):
        if value.startswith("open.spotify.com/"): value="https://"+value
        u=urllib.parse.urlparse(value)
        if u.scheme!="https" or u.netloc.lower()!="open.spotify.com":
            raise ValueError("Only direct Spotify track links are accepted (no shortened links).")
        m=re.fullmatch(r"/(?:intl-[a-zA-Z-]+/)?track/([A-Za-z0-9]{22})/?",u.path)
        if not m: raise ValueError("Only track links are accepted, not albums or playlists.")
        return "track",m[1]
    return "search",value
