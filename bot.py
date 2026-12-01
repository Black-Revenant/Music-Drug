import asyncio, os, sqlite3, time
from dataclasses import dataclass, field
import aiohttp, discord
from discord.ext import commands, tasks
from dotenv import load_dotenv
load_dotenv()
bot = commands.Bot(command_prefix='!', intents=discord.Intents.default())
db = sqlite3.connect(os.getenv('DATABASE_PATH','music.db'))
db.execute('CREATE TABLE IF NOT EXISTS playlist(user INTEGER, name TEXT, query TEXT, UNIQUE(user,name,query))')
from music import Track, search, discover, import_playlist, catalog
import cloud
import random
from datetime import datetime, timezone
@dataclass
class Player:
    auto: bool = False
    idle: float = 0
    queue: list = field(default_factory=list)
    history: list = field(default_factory=list)
    current: Track | None = None
    panel: object = None
    channel: object = None
    volume: float = .8
    loop: str = 'off'
    started: float = 0
    offset: float = 0
    paused: float = 0
    generation: int = 0
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
players = {}
def state(g): return players.setdefault(g.id, Player())
def elapsed(p): return max(0,p.offset+(p.paused or time.monotonic())-p.started) if p.current else 0
def embed(p):
    t=p.current
    e=discord.Embed(title='☕ MUSIC CAFE',color=0x9364df,description='Ready for your next song' if not t else f'**{discord.utils.escape_markdown(t.title)}**\n{discord.utils.escape_markdown(t.artist)}')
    if t:
        if t.image: e.set_thumbnail(url=t.image)
        n=int(elapsed(p)); d=t.duration; k=min(12,int(n/max(d,1)*12))
        e.add_field(name='Paused' if p.paused else 'Now playing',value=f'{"━"*k}●{"─"*(12-k)}\n{n//60}:{n%60:02} / {d//60}:{d%60:02}',inline=False)
    e.set_footer(text=f'Volume {int(p.volume*100)}% • Queue {len(p.queue)} • Loop {p.loop}')
    return e
async def refresh(g):
    p=state(g)
    if p.channel:
        try:
            if p.panel: await p.panel.edit(embed=embed(p),view=Controls())
            else: p.panel=await p.channel.send(embed=embed(p),view=Controls())
        except discord.NotFound: p.panel=None
        except discord.HTTPException: pass
async def advance(g, natural=False):
    p=state(g)
    async with p.lock:
        old=p.current
        if old and natural and p.loop=='song': p.queue.insert(0,old)
        elif old:
            p.history.append(old); p.history=p.history[-30:]
            if natural and p.loop=='queue': p.queue.append(old)
        if natural and p.auto and not p.queue and old:
            options=[t for t in catalog() if t.artist==old.artist and t not in p.history]
            if options: p.queue.append(random.choice(options))
        p.current=None; p.paused=0; p.offset=0
        vc=g.voice_client
        while vc and vc.is_connected() and p.queue:
            t=p.queue.pop(0)
            try:
                source=discord.PCMVolumeTransformer(discord.FFmpegPCMAudio(t.url,before_options='-nostdin -protocol_whitelist file,pipe',options='-vn'),volume=p.volume)
                p.generation+=1; gen=p.generation
                def done(err):
                    async def finish():
                        if p.generation==gen: await advance(g,not bool(err))
                    asyncio.run_coroutine_threadsafe(finish(),bot.loop)
                vc.play(source,after=done); p.current=t; p.started=time.monotonic(); break
            except Exception as exc:
                print('Playback failed:',type(exc).__name__)
    await refresh(g)
async def check(i):
    if not i.guild or not i.user.voice or not i.user.voice.channel: raise ValueError('Join a voice channel first.')
    vc=i.guild.voice_client
    if vc and vc.channel!=i.user.voice.channel: raise ValueError('Join my voice channel first.')
    return state(i.guild)
async def action(i,a):
    p=await check(i); vc=i.guild.voice_client
    if a=='queue': return '\n'.join(f'{j+1}. {t.title} — {t.artist}' for j,t in enumerate(p.queue[:15]))[:1800] or 'Queue is empty.'
    if a=='favorite':
        if not p.current: return 'Nothing playing.'
        db.execute('INSERT OR IGNORE INTO playlist VALUES(?,?,?)',(i.user.id,'favorites',p.current.title+' '+p.current.artist)); db.commit(); return 'Saved to favorites.'
    if a=='auto': p.auto=not p.auto
    elif a=='shuffle':
        import random; random.shuffle(p.queue)
    elif a=='loop': p.loop={'off':'song','song':'queue','queue':'off'}[p.loop]
    elif not vc: return 'Not connected.'
    elif a=='pause':
        if vc.is_playing(): vc.pause(); p.paused=time.monotonic()
        elif vc.is_paused(): vc.resume(); p.started+=time.monotonic()-p.paused; p.paused=0
    elif a in ('skip','stop','previous','disconnect'):
        p.generation+=1; vc.stop()
        if a in ('stop','disconnect'): p.queue.clear(); p.current=None; p.paused=0; p.auto=False
        if a=='previous' and p.history:
            if p.current: p.queue.insert(0,p.current)
            p.queue.insert(0,p.history.pop()); p.current=None
        if a=='disconnect': await vc.disconnect()
        elif a in ('skip','previous'): await advance(i.guild)
    await refresh(i.guild); return f'{a.title()} updated.'
class Controls(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for a,label in [('previous','⏮'),('pause','⏯'),('skip','⏭'),('stop','⏹'),('loop','🔁'),('queue','Queue'),('shuffle','Shuffle'),('favorite','Favorite'),('auto','Auto'),('disconnect','Leave')]:
            b=discord.ui.Button(label=label,custom_id='cafe:'+a,style=discord.ButtonStyle.secondary)
            async def cb(i,a=a):
                await i.response.defer(ephemeral=True)
                try: await i.followup.send(await action(i,a),ephemeral=True)
                except ValueError as e: await i.followup.send(str(e),ephemeral=True)
            b.callback=cb; self.add_item(b)
async def enqueue(i,t):
    p=await check(i)
    if not i.guild.voice_client: await i.user.voice.channel.connect(self_deaf=True)
    p.channel=i.user.voice.channel
    if len(p.queue)>=100: raise ValueError("Queue full.")
    p.queue.append(t)
    if not p.current: await advance(i.guild)
    else: await refresh(i.guild)
class Choices(discord.ui.View):
    def __init__(self,tracks,user):
        super().__init__(timeout=60); self.user=user
        select=discord.ui.Select(placeholder='Choose exact song',options=[discord.SelectOption(label=t.title[:100],description=t.artist[:100],value=str(j)) for j,t in enumerate(tracks)])
        async def cb(i):
            if i.user.id!=self.user: return await i.response.send_message('Not your search.',ephemeral=True)
            await i.response.defer(ephemeral=True)
            try: await enqueue(i,tracks[int(select.values[0])]); await i.edit_original_response(content='Song queued.',view=None)
            except Exception as e: await i.followup.send(str(e),ephemeral=True)
        select.callback=cb; self.add_item(select)
@bot.tree.command(description='Search songs and choose the exact match')
async def play(i:discord.Interaction, song:str):
    await i.response.defer(ephemeral=True)
    try:
        await check(i); tracks=await search(song)
        if not tracks: return await i.followup.send('No approved audio match. Use /discover_music for YouTube Music results.',ephemeral=True)
        await i.followup.send('Choose your song:',view=Choices(tracks,i.user.id),ephemeral=True)
    except Exception as e: await i.followup.send(str(e),ephemeral=True)
@bot.tree.command(description='Set playback volume')
async def volume(i:discord.Interaction, percent:discord.app_commands.Range[int,0,100]):
    try:
        p=await check(i); p.volume=percent/100; vc=i.guild.voice_client
        if vc and vc.source: vc.source.volume=p.volume
        await i.response.send_message(f'Volume {percent}%',ephemeral=True); await refresh(i.guild)
    except ValueError as e: await i.response.send_message(str(e),ephemeral=True)
@bot.tree.command(description='Save, view or load a personal playlist')
async def playlist(i:discord.Interaction, operation:str, name:str='favorites'):
    await i.response.defer(ephemeral=True)
    try:
        p=await check(i)
        if operation=='save' and p.current:
            db.execute('INSERT OR IGNORE INTO playlist VALUES(?,?,?)',(i.user.id,name,p.current.title+' '+p.current.artist)); db.commit(); msg='Saved.'
        elif operation in ('view','load','delete'):
            rows=db.execute('SELECT query FROM playlist WHERE user=? AND name=?',(i.user.id,name)).fetchall()
            if operation=='delete': db.execute('DELETE FROM playlist WHERE user=? AND name=?',(i.user.id,name)); db.commit(); msg='Deleted.'
            elif operation=='view': msg='\n'.join(r[0] for r in rows)[:1800] or 'Empty playlist.'
            else:
                count=0
                for (q,) in rows[:30]:
                    tracks=await search(q)
                    if tracks: await enqueue(i,tracks[0]); count+=1
                msg=f'Queued {count} tracks.'
        else: msg='Use save, view, load or delete. Save requires a playing song.'
        await i.followup.send(msg,ephemeral=True)
    except Exception as e: await i.followup.send(str(e),ephemeral=True)
for name in ['pause','skip','stop','previous','queue','shuffle','loop','favorite','auto','disconnect']:
    def register(name):
        async def cmd(i:discord.Interaction):
            await i.response.defer(ephemeral=True)
            try: await i.followup.send(await action(i,name),ephemeral=True)
            except ValueError as e: await i.followup.send(str(e),ephemeral=True)
        bot.tree.command(name=name,description=f'Music Cafe {name}')(cmd)
    register(name)
@tasks.loop(seconds=15)
async def update():
    for g in bot.guilds:
        if g.id not in players: continue
        p=state(g); vc=g.voice_client
        if vc and not any(not m.bot for m in vc.channel.members):
            p.idle=p.idle or time.monotonic()
            if time.monotonic()-p.idle>120:
                p.generation+=1; p.queue.clear(); p.current=None; await vc.disconnect(); await refresh(g)
        else: p.idle=0
        if p.current: await refresh(g)
@bot.event
async def on_ready():
    if not update.is_running():
        await bot.tree.sync(); update.start(); cloud_loop.start(); bot.add_view(Controls())
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.listening,name='/play | Music Cafe'))
    print(f'Online: {bot.user}')
@bot.tree.command(description='Discover music on YouTube Music')
async def discover_music(i:discord.Interaction, query:str):
    await i.response.defer(ephemeral=True)
    try:
        rows=await discover(query)
        await i.followup.send(('\n'.join(f'{t.title} — {t.artist} https://music.youtube.com/watch?v={t.video_id}' for t in rows))[:1900] or 'No results.',ephemeral=True)
    except Exception: await i.followup.send('Discovery unavailable.',ephemeral=True)
@bot.tree.command(description='Import approved matches from a YouTube Music playlist ID')
async def import_music(i:discord.Interaction, playlist_id:str):
    await i.response.defer(ephemeral=True)
    try:
        await check(i); rows=await import_playlist(playlist_id)
        for t in rows: await enqueue(i,t)
        await i.followup.send(f'Queued {len(rows)} approved matches.',ephemeral=True)
    except Exception: await i.followup.send('Import failed or queue full.',ephemeral=True)
@bot.tree.command(description='Open synchronized lyrics in LRCLIB search')
async def lyrics(i:discord.Interaction):
    from urllib.parse import urlencode
    p=await check(i)
    if not p.current: return await i.response.send_message('Nothing playing.',ephemeral=True)
    await i.response.send_message('Lyrics lookup: https://lrclib.net/search?'+urlencode({'q':p.current.query}),ephemeral=True)
@tasks.loop(seconds=20)
async def cloud_loop():
    if not cloud.enabled(): return
    try:
        now=datetime.now(timezone.utc).isoformat()
        for g in bot.guilds:
            if g.id not in players: continue
            p=state(g); t=p.current
            await cloud.request('POST','cafe_status',json={'guild_id':str(g.id),'title':t.title if t else None,'artist':t.artist if t else None,'artwork':t.image if t else None,'paused':bool(p.paused),'volume':int(p.volume*100),'queue':[x.title for x in p.queue[:20]],'updated_at':now})
        for r in await cloud.request('GET','cafe_commands',params={'order':'id.asc','limit':'20'}):
            await cloud.request('DELETE','cafe_commands',params={'id':'eq.'+str(r['id'])})
            if (datetime.now(timezone.utc)-datetime.fromisoformat(r['created_at'])).total_seconds()>60: continue
            g=bot.get_guild(int(r['guild_id'])); vc=g.voice_client if g else None
            if not vc: continue
            p=state(g); a=r['action']
            if a=='volume':
                p.volume=max(0,min(100,int(r['value'])))/100
                if vc.source: vc.source.volume=p.volume
            elif a=='pause':
                if vc.is_playing(): vc.pause(); p.paused=time.monotonic()
                elif vc.is_paused(): vc.resume(); p.started+=time.monotonic()-p.paused; p.paused=0
            elif a in ('skip','stop'):
                p.generation+=1; vc.stop()
                if a=='stop': p.queue.clear(); p.current=None; p.auto=False; p.paused=0
                else: await advance(g)
            await refresh(g)
    except Exception as e: print('Cloud sync failed:',type(e).__name__)
if __name__=='__main__': bot.run(os.environ['DISCORD_TOKEN'])
