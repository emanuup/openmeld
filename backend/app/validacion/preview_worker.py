"""Internal stdlib static test worker. Started with Python -I."""
import hmac
import json
import mimetypes
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import shutil
import sys
from urllib.parse import unquote,urlsplit

def main():
    cfg=json.loads(sys.stdin.buffer.readline(65536))
    root=Path(cfg["root"]).resolve(strict=True)
    prefix=cfg["prefix"];token=cfg["token"]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):self.serve_file(True)
        def do_HEAD(self):self.serve_file(False)
        def serve_file(self,body):
            recibido=self.headers.get("X-OpenMeld-Validacion","")
            if self.headers.get("Host")!=f"127.0.0.1:{self.server.server_port}" or not recibido.isascii() or not hmac.compare_digest(recibido,token):
                self.send_error(404);return
            u=urlsplit(self.path)
            path=unquote(u.path)
            if u.scheme or u.netloc or not path.startswith(prefix) or "%" in path or "\\" in path or any(x in (".","..") for x in path.split("/")):
                self.send_error(404);return
            rel=path[len(prefix):] or "index.html"
            target=root/rel
            try:
                if any(x.is_symlink() or getattr(x.lstat(),"st_file_attributes",0)&0x400 for x in (target,*target.parents) if x==target or root in x.parents):
                    raise ValueError
                target=target.resolve(strict=True)
                if not target.is_relative_to(root) or not target.is_file():raise ValueError
                with target.open("rb") as f:
                    self.send_response(200);self.send_header("Content-Type",mimetypes.guess_type(target.name)[0] or "application/octet-stream")
                    self.send_header("Content-Length",str(target.stat().st_size));self.send_header("Cache-Control","no-store")
                    self.send_header("X-Content-Type-Options","nosniff");self.end_headers()
                    if body:shutil.copyfileobj(f,self.wfile)
            except (OSError,ValueError):self.send_error(404)
    server=ThreadingHTTPServer(("127.0.0.1",cfg["port"]),Handler)
    server.daemon_threads=True
    print(server.server_port,flush=True)
    server.serve_forever()
if __name__=="__main__":main()
