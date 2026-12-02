import re, subprocess, tempfile, urllib.request, urllib.parse
from pathlib import Path

DEATH = re.compile(r"you have died|you are dead|resurrect in town|resurrect at checkpoint|respawn at checkpoint|respawn in town", re.I)

def detect_thumbnail(clip):
    url = clip.get("thumbnail_url", "")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith((".twitch.tv", ".jtvnw.net", ".ttvnw.net")):
        return None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/"thumb.jpg"
            dst = Path(tmp)/"large.png"
            with urllib.request.urlopen(url, timeout=5) as r:
                data = r.read(2*1024*1024+1)
            if len(data)>2*1024*1024: return None
            src.write_bytes(data)
            subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-i",str(src),"-vf","scale=1440:-2,format=gray","-frames:v","1",str(dst)],check=True,timeout=5)
            result=subprocess.run(["tesseract",str(dst),"stdout","--psm","11"],capture_output=True,text=True,timeout=5)
            match=DEATH.search(" ".join(result.stdout.split()))
            return match.group(0) if match else ""
    except Exception as exc:
        print("Thumbnail unavailable:",type(exc).__name__)
        return None
