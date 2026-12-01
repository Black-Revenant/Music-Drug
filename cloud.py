import os, aiohttp
async def request(method, table, **kwargs):
    url=os.environ['SUPABASE_URL'].rstrip('/')+'/rest/v1/'+table
    key=os.environ['SUPABASE_SERVICE_ROLE_KEY']
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as s:
        async with s.request(method,url,headers={'apikey':key,'Authorization':'Bearer '+key,'Prefer':'resolution=merge-duplicates,return=representation'},**kwargs) as r:
            r.raise_for_status(); return await r.json() if r.status!=204 else []
def enabled(): return bool(os.getenv('SUPABASE_URL') and os.getenv('SUPABASE_SERVICE_ROLE_KEY'))
async def save(user,name,query):
    await request('POST','cafe_playlists',json={'user_id':str(user),'name':name,'query':query})
async def load(user,name):
    return [(r['query'],) for r in await request('GET','cafe_playlists',params={'user_id':'eq.'+str(user),'name':'eq.'+name,'select':'query','limit':'100'})]
