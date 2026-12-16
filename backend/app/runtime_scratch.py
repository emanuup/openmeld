"""Bounded, disposable QA output volume. The tested application gets no
host directory. A trusted, read-only keeper holds the tmpfs until the
trusted runtime has inspected and copied the exact expected files.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import secrets

CPU = 0.25
MEMORY_MIB = 128

# This source is owned by OpenMeld, never supplied by the application.
_INSPECT = """
import json, os, stat, sys
from pathlib import Path
root=Path('/openmeld-output')
expected=set(json.loads(sys.argv[1]))
max_file,max_total,max_entries=map(int,sys.argv[2:])
found=set()
count=0
total=0
for current,dirs,files in os.walk(root,followlinks=False):
    for name in dirs+files:
        p=Path(current)/name
        rel=p.relative_to(root).as_posix()
        st=p.lstat()
        count+=1
        if count>max_entries:
            raise ValueError('Too many output entries')
        if stat.S_ISDIR(st.st_mode):
            if not any(x.startswith(rel+'/') for x in expected):
                raise ValueError('Unexpected output directory')
            continue
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or rel not in expected:
            raise ValueError('Unexpected or nonregular output file')
        if st.st_size>max_file:
            raise ValueError('Output file exceeds size')
        total+=st.st_size
        if total>max_total:
            raise ValueError('Output exceeds total size')
        found.add(rel)
if found!=expected:
    raise ValueError('Missing output file')
print(json.dumps({'bytes':total,'files':len(found)}))
"""


async def _thread(fn,*args,**kwargs):
    # A cancelled await must not race cleanup against a still-running Docker
    # client. Wait for that bounded command to finish, then propagate cancellation.
    task=asyncio.create_task(asyncio.to_thread(fn,*args,**kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        try:await task
        except Exception:pass
        raise


def _remove(docker,kind,name):
    try:
        docker(kind,"rm",*(["-f"] if kind=="container" else []),name,timeout=20)
    except RuntimeError:
        if kind=="container":
            remaining=docker("ps","-aq","--filter","name=^/"+name+"$",timeout=15)
        else:
            remaining=docker("volume","ls","-q","--filter","name=^"+name+"$",timeout=15)
        if remaining.strip():raise RuntimeError("No se pudo limpiar el espacio temporal de QA.")


@asynccontextmanager
async def output_volume(docker,image,usuario,size_mib,timeout):
    if type(size_mib) is not int or size_mib<1:
        raise ValueError("Cuota de salida no verificable.")
    uid,gid=map(int,usuario.split(":"))
    if uid<=0 or gid<=0:raise ValueError("UID/GID de salida no autorizado.")
    token=secrets.token_hex(12)
    volume="openmeld-qa-output-"+token
    keeper=volume+"-keeper"
    opts=f"size={size_mib}m,nr_inodes=16384,uid={uid},gid={gid},mode=0700,nosuid,nodev,noexec"
    try:
        await _thread(docker,"volume","create","--driver","local","--label","openmeld.managed=1",
            "--opt","type=tmpfs","--opt","device=tmpfs","--opt","o="+opts,volume,timeout=20)
        await _thread(docker,"run","-d","--rm","--name",keeper,"--pull","never","--network","none",
            "--user",usuario,"--read-only","--cap-drop","ALL","--security-opt","no-new-privileges",
            "--cpus",str(CPU),"--memory",str(MEMORY_MIB)+"m","--pids-limit","32",
            "--mount",f"type=volume,source={volume},target=/openmeld-output,readonly,volume-nocopy",
            "--entrypoint","python",image,"-I","-c","import time;time.sleep("+str(timeout+180)+")",timeout=30)
        yield volume,keeper
    finally:
        try:await _thread(_remove,docker,"container",keeper)
        finally:await _thread(_remove,docker,"volume",volume)


async def collect(docker,keeper,dest,paths,max_file,max_total,max_entries):
    import json
    raw=await _thread(docker,"exec",keeper,"python","-I","-c",_INSPECT,
                      json.dumps(paths),str(max_file),str(max_total),str(max_entries),timeout=30)
    data=json.loads(raw)
    if (type(data.get("bytes")) is not int or not 0<=data["bytes"]<=max_total
            or data.get("files")!=len(paths)):
        raise ValueError("Inventario temporal de QA incompleto.")
    from . import runtime_policy
    runtime_policy.ensure_disk(dest,data["bytes"])
    await _thread(docker,"cp",keeper+":/openmeld-output/.",str(dest.resolve()),timeout=60)
    return data
