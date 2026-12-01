const crypto = require('node:crypto');
module.exports = async (req,res)=>{
 res.setHeader('Cache-Control','no-store');
 const secret=process.env.DASHBOARD_PASSWORD;
 const hash=x=>crypto.createHash('sha256').update(x).digest();
 if(!secret||!crypto.timingSafeEqual(hash(req.headers.authorization||''),hash('Bearer '+secret))) return res.status(401).json({error:'Unauthorized'});
 const url=process.env.SUPABASE_URL, key=process.env.SUPABASE_SERVICE_ROLE_KEY;
 if(!url||!key) return res.status(503).json({error:'Database not configured'});
 const headers={apikey:key,Authorization:'Bearer '+key,'Content-Type':'application/json'};
 try {
 if(req.method==='GET'){
 const r=await fetch(url+'/rest/v1/cafe_status?select=*&order=updated_at.desc&limit=100',{headers}); if(!r.ok) throw Error(); return res.json(await r.json());
 }
 if(req.method!=='POST') return res.status(405).end();
 const {guild_id,action,value}=req.body||{};
 if(!/^\d{15,22}$/.test(guild_id)||!['pause','skip','stop','volume'].includes(action)||(action==='volume'&&(!Number.isInteger(value)||value<0||value>100))) return res.status(400).json({error:'Invalid command'});
 const r=await fetch(url+'/rest/v1/cafe_commands',{method:'POST',headers,body:JSON.stringify({guild_id,action,value:action==='volume'?value:null})}); if(!r.ok) throw Error(); return res.status(202).json({queued:true});
 } catch {return res.status(502).json({error:'Database unavailable'});}
};
