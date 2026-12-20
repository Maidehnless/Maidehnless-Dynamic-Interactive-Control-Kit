"""Optional Windows GSMTC read-only metadata fallback."""
import asyncio
import base64
import io
from PIL import Image

async def watch(controller, stop):
    try:
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status
        from winrt.windows.storage.streams import DataReader
        manager = await Manager.request_async()
    except Exception as e:
        controller.fallback_error("Windows fallback unavailable: "+type(e).__name__)
        return
    old_key = None; cover = ""
    while not stop.is_set():
        try:
            session=next((s for s in manager.get_sessions() if "spotify" in s.source_app_user_model_id.lower()),None)
            track=None
            if session:
                props=await session.try_get_media_properties_async()
                state=session.get_playback_info().playback_status
                title=props.title or ""; artists=props.artist or ""
                key=(title,artists,props.album_title)
                if key!=old_key:
                    cover=""; old_key=key
                if not cover and props.thumbnail and title:
                    try:
                        stream=await props.thumbnail.open_read_async()
                        try:
                            if 0 < stream.size <= 4_000_000:
                                reader=DataReader(stream)
                                try:
                                    count=await reader.load_async(int(stream.size))
                                    buf=bytearray(count); reader.read_bytes(buf)
                                    with Image.open(io.BytesIO(buf)) as im:
                                        im.thumbnail((512,512))
                                        out=io.BytesIO(); im.convert("RGB").save(out,format="JPEG",quality=85)
                                    cover="data:image/jpeg;base64,"+base64.b64encode(out.getvalue()).decode()
                                finally: reader.close()
                        finally: stream.close()
                    except Exception: pass
                if title and state in (Status.PLAYING,Status.PAUSED):
                    track=dict(id="windows:"+title+"|"+artists,title=title,artists=artists,album=props.album_title or "",cover=cover,link="",playing=state==Status.PLAYING)
            else: old_key=None; cover=""
            controller.update_fallback(track)
        except Exception as e:
            controller.fallback_error("Windows media read failed: "+type(e).__name__)
            await asyncio.sleep(2)
        await asyncio.sleep(2)
def run(controller, stop):
    asyncio.run(watch(controller,stop))
