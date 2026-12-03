import os, json, re, datetime as dt, urllib.request, urllib.parse, html, time
from pathlib import Path

def main():
    key=os.getenv("YOUTUBE_API_KEY","").strip()
    if not key:
        print("YouTube disabled: add YOUTUBE_API_KEY")
        return
    now=dt.datetime.now(dt.timezone.utc)
    path=Path("state/youtube.json")
    path.parent.mkdir(exist_ok=True)
    state=json.loads(path.read_text()) if path.exists() else {}
    seen={k:v for k,v in state.get("seen",{}).items() if dt.datetime.fromisoformat(v)>now-dt.timedelta(days=7)}
    last=state.get("last")
    if last and now-dt.datetime.fromisoformat(last)<dt.timedelta(minutes=60):
        print("YouTube hourly cooldown")
        return
    state={"last":now.isoformat(),"seen":seen}
    path.write_text(json.dumps(state))
    pattern=re.compile(r"\b(rip|ripped|death|dead|died|dies|one[ -]?shot|killed|one tapped|ripbozo)\b",re.I)
    candidates=[]
    for q in ["Path of Exile hardcore death|rip|oneshot","Path of Exile 2 hardcore death|rip|oneshot"]:
        params=dict(key=key,part="snippet",type="video",q=q,order="date",maxResults=25,publishedAfter=(now-dt.timedelta(hours=48)).isoformat().replace("+00:00","Z"))
        try:
            with urllib.request.urlopen("https://www.googleapis.com/youtube/v3/search?"+urllib.parse.urlencode(params),timeout=20) as r:
                items=json.load(r).get("items",[])
        except Exception as e:
            print("YouTube request failed:",type(e).__name__,getattr(e,"code",""))
            continue
        for item in items:
            vid=item["id"]["videoId"]
            s=item["snippet"]
            title=html.unescape(s["title"])
            if vid in seen or not pattern.search(title): continue
            if not re.search(r"path of exile|\bpoe[12]?\b",title+" "+s.get("description",""),re.I): continue
            candidates.append((vid,title,s))
    count=0
    for vid,title,s in candidates:
        if vid in seen or count>=5: continue
        payload={"allowed_mentions":{"parse":[]},"embeds":[{"title":title[:256],"url":"https://www.youtube.com/watch?v="+vid,"description":"YouTube | Possible RIP — manual review required\nCreator: "+s["channelTitle"],"color":16711680}]}
        req=urllib.request.Request(os.environ["DISCORD_WEBHOOK_URL"],data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","User-Agent":"PoERipHunter/2.0"})
        with urllib.request.urlopen(req,timeout=20): pass
        seen[vid]=now.isoformat()
        path.write_text(json.dumps(state))
        count+=1
        time.sleep(1)
    print("YouTube alerts:",count)

if __name__=="__main__":
    main()
