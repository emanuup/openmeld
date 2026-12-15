"""Trusted Docker helper: registry-only CONNECT and immutable cache inspection.
Executed in the pinned helper container, never imported from a project.
"""
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import select
import socket
import socketserver
import stat
import sys

def inventario(root):
    root=Path(root)
    h=hashlib.sha256()
    total=count=0
    seen=set()
    for p in sorted(root.rglob("*")):
        rel=p.relative_to(root).as_posix()
        if any(not x or x.rstrip(" .")!=x or re.search(r'[<>:"\\|?*\x00-\x1f]',x)
               or re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?",x)
               for x in rel.split("/")) or rel.casefold() in seen:
            raise ValueError("Non-portable cache path")
        seen.add(rel.casefold())
        st=p.lstat()
        if stat.S_ISDIR(st.st_mode):
            h.update(b"D"+rel.encode()+b"\0"+str(stat.S_IMODE(st.st_mode)).encode()+b"\0")
            continue
        if not stat.S_ISREG(st.st_mode):
            raise ValueError("Cache contains a link or special file")
        count+=1;total+=st.st_size
        h.update(b"F"+rel.encode()+b"\0"+str(stat.S_IMODE(st.st_mode)).encode()+b"\0")
        f=hashlib.sha256()
        with p.open("rb") as r:
            for chunk in iter(lambda:r.read(1024*1024),b""):f.update(chunk)
        h.update(f.digest())
    return {"sha256":h.hexdigest(),"bytes":total,"archivos":count}

class Relay(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(15)
        upstream=None
        try:
            line=self.rfile.readline(4097).decode("ascii").strip()
            parts=line.split()
            if len(parts)!=3 or parts[0]!="CONNECT" or parts[2] not in ("HTTP/1.0","HTTP/1.1"):
                raise ValueError
            host,sep,port=parts[1].rpartition(":")
            if sep!=":" or port!="443" or host.lower() not in self.server.registros:
                raise ValueError
            size=0
            while True:
                header=self.rfile.readline(4097)
                size+=len(header)
                if not header or size>16384:raise ValueError
                if header in (b"\r\n",b"\n"):break
            # Resolve once, reject non-public addresses, connect to the checked IP.
            addresses=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
            if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global or
                                    ipaddress.ip_address(a[4][0]).is_multicast for a in addresses):
                raise ValueError
            for af,kind,proto,_,addr in addresses:
                sock=socket.socket(af,kind,proto);sock.settimeout(15)
                try:sock.connect(addr);upstream=sock;break
                except OSError:sock.close()
            if upstream is None:raise ValueError
            self.connection.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
            upstream.settimeout(60);self.connection.settimeout(60)
            while True:
                ready,_,_=select.select([self.connection,upstream],[],[],60)
                if not ready:return
                for source in ready:
                    data=source.recv(65536)
                    if not data:return
                    (upstream if source is self.connection else self.connection).sendall(data)
        except (OSError,UnicodeError,ValueError):
            if upstream is None:
                try:self.connection.sendall(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
                except OSError:pass
        finally:
            if upstream is not None:upstream.close()

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True

if __name__=="__main__":
    if sys.argv[1]=="inventario":
        print(json.dumps(inventario(sys.argv[2])))
    elif sys.argv[1]=="proxy":
        with Server(("0.0.0.0",8080),Relay) as server:
            server.registros=set(sys.argv[2:])
            server.serve_forever()
    else:
        raise SystemExit(2)
