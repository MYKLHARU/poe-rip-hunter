import os, json, re, datetime as dt, urllib.request, urllib.parse, time
from pathlib import Path
from death_ocr import detect

def request(url, data=None, headers=None):
    req=urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b'{}')

cid=os.environ['TWITCH_CLIENT_ID']; secret=os.environ['TWITCH_CLIENT_SECRET']
token=request('https://id.twitch.tv/oauth2/token',urllib.parse.urlencode(dict(client_id=cid,client_secret=secret,grant_type='client_credentials')).encode())['access_token']
def helix(endpoint, **params):
    return request('https://api.twitch.tv/helix/'+endpoint+'?'+urllib.parse.urlencode(params,doseq=True),headers={'Client-ID':cid,'Authorization':'Bearer '+token})

path=Path('state/seen.json'); path.parent.mkdir(exist_ok=True)
seen=json.loads(path.read_text()) if path.exists() else {}
now=dt.datetime.now(dt.timezone.utc); cutoff=now-dt.timedelta(days=7)
seen={k:v for k,v in seen.items() if dt.datetime.fromisoformat(v)>cutoff}
pattern=re.compile(r'\b(rip|dead|death|died|dies|one[ -]?shot|ripbozo|hardcore death|what killed|back to softcore)\b',re.I)
candidates=[]
ocr_attempts=0
ocr_start=time.monotonic()
for game in helix('games',name=['Path of Exile','Path of Exile 2'])['data']:
    params=dict(game_id=game['id'],started_at=(now-dt.timedelta(hours=2)).isoformat(),ended_at=now.isoformat(),first=100)
    for _ in range(10):
        page=helix('clips',**params)
        for c in page['data']:
            if c['id'] in seen: continue
            reason = "Title match" if pattern.search(c['title']) else None
            if not reason and os.getenv("TWITCH_CLIP_USER_TOKEN") and c["broadcaster_id"] in os.getenv("OCR_BROADCASTER_IDS","").split(",") and ocr_attempts < 2 and time.monotonic()-ocr_start < 90:
                ocr_attempts += 1
                match = detect(c,cid)
                if match: reason = "OCR death-screen match: " + match
            if not reason: continue
            c["reason"] = reason
            age=max(5,(now-dt.datetime.fromisoformat(c['created_at'].replace('Z','+00:00'))).total_seconds()/60)
            score=c['view_count']/age*(2 if re.search(r'\b(hc|hardcore)\b',c['title'],re.I) else 1)
            candidates.append((score,c,game['name']))
        cursor=page.get('pagination',{}).get('cursor')
        if not cursor: break
        params['after']=cursor
for score,c,game in sorted(candidates,key=lambda x:x[0],reverse=True)[:10]:
    if c['id'] in seen: continue
    payload={'allowed_mentions':{'parse':[]},'embeds':[{'title':c['title'][:256],'url':c['url'],'description':f"Possible death — {game}\nDetection: {c['reason']}\nStreamer: {c['broadcaster_name']}\nViews: {c['view_count']} | Priority: {score:.1f}",'color':15158332}]}
    request(os.environ['DISCORD_WEBHOOK_URL'],json.dumps(payload).encode(),{'Content-Type':'application/json','User-Agent':'PoERipHunter/1.0'})
    seen[c['id']]=now.isoformat(); path.write_text(json.dumps(seen,indent=2)); time.sleep(1)
path.write_text(json.dumps(seen,indent=2))
print(f'Found {len(candidates)} candidate clips')
