// Trusted fixed-target HTTP ingress for OpenMeld's private service network.
// No proxy CONNECT, WebSocket tunnel, arbitrary host or external forwarding.
const http = require('node:http');
const target=process.env.OPENMELD_UPSTREAM || 'app';
const port=Number(process.env.OPENMELD_PORT || 8080);
if(!/^[a-z][a-z0-9_-]{0,40}$/.test(target)||!Number.isInteger(port)||port<1024||port>65535)throw new Error('Invalid trusted upstream');
const security = {
  'content-security-policy': "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; form-action 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; worker-src 'none'",
  'referrer-policy': 'no-referrer',
  'x-content-type-options': 'nosniff',
  'cache-control': 'no-store',
  'x-frame-options': 'DENY',
};
const hop = new Set(['connection','keep-alive','proxy-authenticate','proxy-authorization','te','trailer','transfer-encoding','upgrade','cookie','authorization','set-cookie']);
function send(res,status,message) {
  if(res.headersSent){res.destroy();return;}
  res.writeHead(status,{'content-type':'text/plain; charset=utf-8',...security});
  res.end(message);
}
const server=http.createServer((req,res)=>{
  const host=req.headers.host||'';
  if(!/^(127\.0\.0\.1|localhost)(:\d{1,5})?$/.test(host))return send(res,403,'Origen local requerido');
  if(!req.url.startsWith('/')||req.url.startsWith('//')||req.url.includes('\\')||req.url.includes('\0'))return send(res,400,'Ruta inválida');
  if(!['GET','HEAD','POST','PUT','PATCH','DELETE','OPTIONS'].includes(req.method))return send(res,405,'Método no admitido');
  if(req.headers.origin&&req.headers.origin!==('http://'+host))return send(res,403,'Origen no autorizado');
  if(req.headers['sec-fetch-site']==='cross-site')return send(res,403,'Origen no autorizado');
  const length=Number(req.headers['content-length']||0);
  if(length>2*1024*1024)return send(res,413,'Solicitud demasiado grande');
  if(['POST','PUT','PATCH'].includes(req.method)&&!req.headers.origin&&!/^application\/json(?:;|$)/i.test(req.headers['content-type']||''))return send(res,403,'Solicitud JSON local requerida');
  const headers={};
  for(const [k,v] of Object.entries(req.headers))if(!hop.has(k)&&!k.startsWith('proxy-')&&!k.startsWith('x-forwarded-'))headers[k]=v;
  headers.host=target+':'+port;
  const upstream=http.request({hostname:target,port,path:req.url,method:req.method,headers,timeout:15000},out=>{
    const h={};
    for(const [k,v] of Object.entries(out.headers))if(!hop.has(k)&&!k.startsWith('access-control-')&&!Object.hasOwn(security,k))h[k]=v;
    if(out.statusCode>=300&&out.statusCode<400){
      const loc=out.headers.location||'';
      if(!loc.startsWith('/')||loc.startsWith('//')||loc.includes('\\')){out.resume();return send(res,502,'Redirección no admitida');}
    }
    res.writeHead(out.statusCode,{...h,...security});
    out.pipe(res);
  });
  upstream.on('timeout',()=>upstream.destroy());
  upstream.on('error',()=>send(res,502,'Servidor local no disponible'));
  let bytes=0;
  req.on('data',chunk=>{bytes+=chunk.length;if(bytes>2*1024*1024){upstream.destroy();send(res,413,'Solicitud demasiado grande');req.destroy();}});
  req.on('error',()=>upstream.destroy());
  res.on('close',()=>upstream.destroy());
  req.pipe(upstream);
});
server.on('connect',(_req,socket)=>socket.destroy());
server.on('upgrade',(_req,socket)=>socket.destroy());
server.requestTimeout=20000;
server.headersTimeout=10000;
server.listen(8080,'0.0.0.0');
