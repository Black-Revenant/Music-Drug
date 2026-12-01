"""Discovery is independent of playback. Only operator-approved local files play."""
import asyncio, json, os, time, unicodedata
from pathlib import Path
from dataclasses import dataclass
from difflib import SequenceMatcher
from collections import OrderedDict
@dataclass
class Track:
    title: str
    artist: str
    url: str = ''
    image: str = ''
    duration: int = 0
    query: str = ''
    video_id: str = ''
    provider: str = 'catalog'

def norm(s): return ' '.join(''.join(c if c.isalnum() else ' ' for c in unicodedata.normalize('NFKC',s).casefold()).split())
def score(a,b): return SequenceMatcher(None,norm(a),norm(b)).ratio()
def catalog():
    root=Path(os.getenv('MEDIA_DIR','media')).resolve()
    rows=json.loads(Path(os.getenv('CATALOG_PATH','catalog.json')).read_text())
    out=[]
    for r in rows:
        if r.get('approved') is not True: continue
        p=(root/r['file']).resolve()
        if not p.is_relative_to(root) or not p.is_file() or p.suffix.lower() not in {'.mp3','.wav','.flac','.ogg','.m4a','.opus'}: continue
        out.append(Track(r['title'],r['artist'],str(p),r.get('image',''),int(r.get('duration',0)),r['title']+' '+r['artist'],r.get('video_id',''),r.get('provider','local')))
    return out

def match(t,rows):
    exact=[r for r in rows if t.video_id and r.video_id==t.video_id]
    if exact: return exact[0]
    candidates=[r for r in rows if score(t.title,r.title)>=.9 and score(t.artist,r.artist)>=.85 and (not t.duration or not r.duration or abs(t.duration-r.duration)<=8)]
    return max(candidates,key=lambda r:score(t.title,r.title)+score(t.artist,r.artist),default=None)
_cache=OrderedDict()
async def discover(q):
    if q in _cache and time.monotonic()-_cache[q][0]<120: return _cache[q][1]
    from ytmusicapi import YTMusic
    def run():
        yt=YTMusic(); results=yt.search(q,filter='songs',limit=8)
        return [Track(x['title'],', '.join(a['name'] for a in x.get('artists',[])),image=(x.get('thumbnails') or [{}])[-1].get('url',''),duration=x.get('duration_seconds') or 0,query=q,video_id=x.get('videoId','')) for x in results if x.get('title')]
    result=await asyncio.wait_for(asyncio.to_thread(run),15)
    _cache[q]=(time.monotonic(),result)
    while len(_cache)>128: _cache.popitem(last=False)
    return result
async def search(q):
    rows=catalog(); found=[]
    try:
        for t in await discover(q):
            r=match(t,rows)
            if r and r not in found: found.append(r)
    except Exception: pass
    for r in sorted(rows,key=lambda r:score(q,r.query),reverse=True):
        if r not in found and (norm(q) in norm(r.query) or score(q,r.query)>=.65): found.append(r)
    return found[:8]
async def import_playlist(pid):
    from ytmusicapi import YTMusic
    data=await asyncio.wait_for(asyncio.to_thread(lambda:YTMusic().get_playlist(pid,limit=50)),20)
    rows=catalog(); out=[]
    for x in data.get('tracks',[]):
        t=Track(x.get('title',''),', '.join(a['name'] for a in x.get('artists',[])),video_id=x.get('videoId',''),duration=x.get('duration_seconds') or 0)
        r=match(t,rows)
        if r: out.append(r)
    return out
