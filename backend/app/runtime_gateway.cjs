// Trusted, fixed local runtime. No repository server code is executed here.
'use strict';
const http=require('node:http'), fs=require('node:fs'), path=require('node:path');
const cfg=JSON.parse(fs.readFileSync('/config/contract.json','utf8'));
const collections=cfg.colecciones;
const root='/public', data='/data';
const mime={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json; charset=utf-8','.svg':'image/svg+xml','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.woff':'font/woff','.woff2':'font/woff2','.ico':'image/x-icon'};
const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
function headers(res) {
  res.setHeader('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data: blob:; font-src 'self' data:; form-action 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'");
  res.setHeader('Cross-Origin-Resource-Policy','same-origin');
  res.setHeader('X-Content-Type-Options','nosniff');
  res.setHeader('Referrer-Policy','no-referrer');
  res.setHeader('Cache-Control','no-store');
}
function json(res,status,obj){res.writeHead(status,{'Content-Type':'application/json; charset=utf-8'});res.end(JSON.stringify(obj));}
function valid(schema,value){
  if(!value||typeof value!=='object'||Array.isArray(value)||Object.keys(value).length!==Object.keys(schema).length)return false;
  return Object.entries(schema).every(([k,t])=>own(value,k)&&(
    t==='texto'?typeof value[k]==='string'&&value[k].length<=1000:
    t==='numero'?typeof value[k]==='number'&&Number.isFinite(value[k])&&Math.abs(value[k])<=1e12:
    t==='booleano'?typeof value[k]==='boolean':false));
}
function readRecord(name,c){
  const f=path.join(data,name+'.json');
  if(!fs.existsSync(f))return c.inicial;
  const s=fs.lstatSync(f);
  if(!s.isFile()||s.size>24000)throw Error('invalid record');
  const value=JSON.parse(fs.readFileSync(f,'utf8'));
  if(!valid(c.campos,value))throw Error('invalid record');
  return value;
}
async function body(req){
  let n=0,parts=[];
  for await(const chunk of req){
    n+=chunk.length;if(n>24000)throw Error('size');
    parts.push(chunk);
  }
  return JSON.parse(Buffer.concat(parts).toString('utf8'));
}
const server=http.createServer(async(req,res)=>{
  headers(res);
  const host=req.headers.host||'';
  if(!/^127\.0\.0\.1:[0-9]{1,5}$/.test(host))return json(res,400,{error:'host'});
  if(req.headers.origin&&req.headers.origin!=='http://'+host)return json(res,403,{error:'origen'});
  let url;
  try{url=new URL(req.url,'http://'+host);}catch{return json(res,400,{error:'ruta'});}
  if(url.host!==host||url.search||url.hash)return json(res,400,{error:'ruta'});
  // Allow opening the panel from OpenMeld, not cross-origin API calls or embeds.
  const apertura= url.pathname==='/' && ['GET','HEAD'].includes(req.method)
    && req.headers['sec-fetch-mode']==='navigate' && req.headers['sec-fetch-dest']==='document';
  if(req.headers['sec-fetch-site'] && !['same-origin','none'].includes(req.headers['sec-fetch-site']) && !apertura)
    return json(res,403,{error:'origen'});
  if(url.pathname==='/api/health'&&req.method==='GET')return json(res,200,{ok:true,perfil:'registro-local-v1'});
  const match=/^\/api\/openmeld\/([a-z][a-z0-9_-]{0,39})$/.exec(url.pathname);
  if(match){
    const name=match[1];
    if(!own(collections,name))return json(res,404,{error:'coleccion'});
    const c=collections[name];
    if(req.method==='GET'){
      try{return json(res,200,readRecord(name,c));}catch{return json(res,500,{error:'datos'});}
    }
    if(req.method!=='PUT')return json(res,405,{error:'metodo'});
    if(req.headers.origin!=='http://'+host||!/^application\/json(?:;|$)/i.test(req.headers['content-type']||''))return json(res,403,{error:'origen o formato'});
    let value;
    try{value=await body(req);}catch{return json(res,400,{error:'registro'});}
    if(!valid(c.campos,value))return json(res,400,{error:'esquema'});
    try{
      const target=path.join(data,name+'.json');
      const temp=target+'.tmp-'+require('node:crypto').randomUUID();
      try{fs.writeFileSync(temp,JSON.stringify(value),{flag:'wx',mode:0o600});fs.renameSync(temp,target);}
      finally{try{fs.unlinkSync(temp);}catch{}}
      return json(res,200,value);
    }catch{return json(res,500,{error:'datos'});}
  }
  if(url.pathname.startsWith('/api/'))return json(res,404,{error:'ruta'});
  if(!['GET','HEAD'].includes(req.method))return json(res,405,{error:'metodo'});
  let rel;
  try{rel=decodeURIComponent(url.pathname);}catch{return json(res,400,{error:'ruta'});}
  if(rel.includes('\\')||rel.includes('\0')||rel.split('/').some(x=>x==='..'||x.startsWith('.')))return json(res,400,{error:'ruta'});
  let file=path.resolve(root,'.'+rel);
  if(!file.startsWith(root+'/')&&file!==root)return json(res,404,{error:'ruta'});
  if(file===root)file=root+'/index.html';
  try{if(!fs.statSync(file).isFile())throw Error('not file');}
  catch{if(path.extname(rel))return json(res,404,{error:'archivo'});file=root+'/index.html';}
  try{
    const st=fs.lstatSync(file);
    if(!st.isFile()||st.size>25*1024*1024)return json(res,404,{error:'archivo'});
    const type=mime[path.extname(file).toLowerCase()];
    if(!type)return json(res,404,{error:'tipo'});
    res.writeHead(200,{'Content-Type':type,'Content-Length':st.size});
    if(req.method==='HEAD')return res.end();
    fs.createReadStream(file).on('error',()=>res.destroy()).pipe(res);
  }catch{return json(res,404,{error:'archivo'});}
});
server.requestTimeout=15000;server.headersTimeout=10000;server.maxConnections=64;
server.listen(8080,'0.0.0.0');
