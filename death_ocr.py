import json, os, re, subprocess, tempfile, urllib.request, urllib.parse
from pathlib import Path

DEATH = re.compile(r"you have died|you are dead|resurrect in town|resurrect at checkpoint|respawn at checkpoint|respawn in town", re.I)

def detect(clip, client_id):
    # Only explicitly authorised broadcasters; token must belong to broadcaster/editor.
    allowed = set(os.getenv("OCR_BROADCASTER_IDS", "").split(","))
    token = os.getenv("TWITCH_CLIP_USER_TOKEN", "").strip()
    editor = os.getenv("TWITCH_EDITOR_ID", "").strip()
    if not token or not editor or clip["broadcaster_id"] not in allowed:
        return None
    query = urllib.parse.urlencode({"editor_id":editor, "broadcaster_id":clip["broadcaster_id"], "clip_id":clip["id"]})
    req = urllib.request.Request("https://api.twitch.tv/helix/clips/downloads?"+query,
        headers={"Client-ID":client_id,"Authorization":"Bearer "+token})
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            data = json.load(response)["data"]
        url = data[0].get("landscape_download_url") if data else None
        if not url or not url.startswith("https://"):
            return None
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp)/"clip.mp4"
            with urllib.request.urlopen(url, timeout=15) as response, video.open("wb") as out:
                remaining = 100*1024*1024
                while True:
                    chunk = response.read(65536)
                    if not chunk: break
                    remaining -= len(chunk)
                    if remaining < 0: return None
                    out.write(chunk)
            subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-i",str(video),"-t","60","-vf","fps=1/3,scale=1280:-2","-frames:v","20",str(Path(tmp)/"frame-%03d.png")],check=True,timeout=30)
            for frame in sorted(Path(tmp).glob("frame-*.png")):
                result = subprocess.run(["tesseract",str(frame),"stdout","--psm","11"],capture_output=True,text=True,timeout=8)
                match = DEATH.search(" ".join(result.stdout.split()))
                if match: return match.group(0)
    except Exception as exc:
        print("OCR unavailable:",type(exc).__name__,getattr(exc,"code",""))
    return None
