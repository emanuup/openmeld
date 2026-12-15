"""Capacity, fail-closed sandbox and checkpoint rollback regression.

No paid inference. Optional Docker probe uses only a uniquely named, inert
fixture with the locally available pinned Python image.
"""
import asyncio
import os
from pathlib import Path
import secrets
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import runtime_policy as policy, runtime_admission as adm, runtime_docker as d
from app.validacion import sandbox
from app import orquestacion_v2 as v2

def reject(fn):
    try:fn()
    except (RuntimeError,ValueError):return
    raise AssertionError("unsafe request accepted")

def fake(*args,timeout=15):
    if args[0]=="info":return "linux 4 4294967296"
    if args[0]=="ps":return ""
    raise AssertionError(args)

async def unit():
    svc=[d.Servicio(nombre="app"+str(i),imagen="python:3.12-alpine",comando=["python","-V"]) for i in range(3)]
    reject(lambda:policy.validate_host(svc,2,2*1024**3))
    assert policy.demand(svc,"runtime",proxy=True)==(3.5,3200)
    reject(lambda:policy.validate_host(svc,4,4*1024**3,proxy=True))
    with patch.object(d,"_docker",return_value="linux 2 2147483648"),patch.object(d,"_pin",side_effect=AssertionError("must reject before pull")):
        # Explicit oversized requests cannot be silently reduced.
        strict=[x.model_copy(update={"recursos_runtime":policy.limits(x,"runtime")}).model_dump() for x in svc]
        reject(lambda:d.planificar({"servicios":strict,"entrada":"app0","modo":"comando"}))
    with patch.dict(os.environ,{"OPENFORGE_SANDBOX":"local"}),patch.object(asyncio,"create_subprocess_exec",side_effect=AssertionError("host execution forbidden")):
        try:await sandbox.ejecutar(["python","-V"],Path("."))
        except ValueError:pass
        else:raise AssertionError("local execution accepted")
    entered=asyncio.Event();release=asyncio.Event()
    async def one():
        async with adm.reserve(fake,(2.0,1024)):
            async with adm.reserve(fake,(1.0,512)):pass
            entered.set()
            await release.wait()
    t=asyncio.create_task(one())
    try:
        await entered.wait()
        try:
            async with adm.reserve(fake,(2.0,1024)):raise AssertionError("overcommit")
        except ValueError:pass
        async with adm.reserve(fake,(1.0,1024)):pass
    finally:
        release.set()
        await t
    async with adm.reserve(fake,(3.0,3072)):pass
    assert not adm._pending
    async def cancel_lease():
        async with adm.reserve(fake,(2.0,1024)):
            await asyncio.sleep(60)
    t=asyncio.create_task(cancel_lease())
    for _ in range(100):
        if adm._pending:break
        await asyncio.sleep(.01)
    t.cancel()
    try:await t
    except asyncio.CancelledError:pass
    assert not adm._pending
    # Cancellation must retain its reservation until the blocking worker
    # actually stops, otherwise another task could start prematurely.
    import threading
    started=threading.Event();finish=threading.Event();cleaned=[]
    def worker():
        started.set();finish.wait(5);return "owned"
    async def blocked():
        async with adm.reserve(fake,(2.0,1024)):
            await adm.blocking(worker,on_cancel=cleaned.append)
    t=asyncio.create_task(blocked())
    try:
        for _ in range(100):
            if started.is_set():break
            await asyncio.sleep(.01)
        assert started.is_set()
        t.cancel();await asyncio.sleep(.05)
        assert adm._pending and not t.done()
    finally:finish.set()
    try:await t
    except asyncio.CancelledError:pass
    assert not adm._pending and cleaned==["owned"]
    with patch.object(policy.shutil,"disk_usage",return_value=type("Disk",(),{"free":100})()):
        reject(lambda:policy.ensure_disk(Path("."),1000))
    def active(*args,timeout=15):
        if args[0]=="ps":return "a"*12+"|stack-a|token-a\n"+"b"*12+"|stack-b|token-b"
        if args[0]=="inspect":
            return "\n".join("1000000000 536870912 0 0" for _ in args[3:])
        raise AssertionError(args)
    assert adm.active_limits(active)==(2.0,1024)
    assert adm.active_limits(active,replace_project="stack-a")== (1.0,512)
    with tempfile.TemporaryDirectory(prefix="openmeld-qa-checkpoint-") as td:
        root=Path(td);src=root/"src";src.mkdir();(src/"x.txt").write_text("old")
        old=v2.checkpoint_nuevo(src,root)
        (src/"x.txt").write_text("new")
        def broken(source,target):
            target.mkdir()
            (target/"partial").write_text("partial")
            raise OSError("simulated disk write failure")
        with patch.object(v2.shutil,"copytree",side_effect=broken):
            try:v2.checkpoint_nuevo(src,root)
            except OSError:pass
            else:raise AssertionError("partial checkpoint was committed")
        assert (root/old/"x.txt").read_text()=="old"
        assert not list(root.glob("staging-*"))
        new=v2.checkpoint_nuevo(src,root)
        assert (root/new/"x.txt").read_text()=="new" and old!=new
    print("PASS legacy capacity, proxy overhead, no host fallback, concurrent admission, cancellation, active accounting and failed checkpoint preservation",flush=True)

async def real():
    image=d._docker("image","inspect","python:3.12-alpine","--format","{{.Id}}",timeout=15)
    name="openmeld-qa-admission-"+secrets.token_hex(10);token=secrets.token_hex(12)
    base=await asyncio.to_thread(adm.active_limits,d._docker)
    try:
        await asyncio.to_thread(d._docker,"run","-d","--rm","--name",name,"--pull","never","--network","none",
            "--user","1000:1000","--read-only","--cap-drop","ALL","--security-opt","no-new-privileges",
            "--label","openmeld.managed=1","--label","openmeld.runtime="+token,
            "--cpus","0.25","--memory","128m","--pids-limit","32","--entrypoint","python",image,
            "-c","import time;time.sleep(120)",timeout=20)
        # Other tests or user services can start/stop concurrently. Check the
        # owned container's actual limits and confirm it is in the live total.
        raw=d._docker("inspect","--format","{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}}",name,timeout=15)
        assert raw=="250000000 134217728",raw
        now=await asyncio.to_thread(adm.active_limits,d._docker)
        assert now[0]>=.25 and now[1]>=128,now
        excluded=await asyncio.to_thread(adm.active_limits,d._docker,replace_token=token)
        assert excluded[0]>=0 and excluded[1]>=0
        available=policy.capacity(*(await asyncio.to_thread(policy.host_capacity,d._docker)))
        try:
            async with adm.reserve(d._docker,available):raise AssertionError("live container overcommit")
        except ValueError:pass
        print("PASS real Docker active resource limits and admission denial",flush=True)
    finally:
        try:await asyncio.to_thread(d._docker,"rm","-f",name,timeout=15)
        except RuntimeError:pass

async def scratch_real():
    from app import runtime_scratch as scratch
    image=d._docker("image","inspect","python:3.12-alpine","--format","{{.Id}}",timeout=15)
    with tempfile.TemporaryDirectory(prefix="openmeld-qa-quota-") as td:
        dest=Path(td)
        async with scratch.output_volume(d._docker,image,"1000:1000",1,30) as (vol,keeper):
            args=["run","--rm","--pull","never","--network","none","--read-only","--user","1000:1000",
                  "--cap-drop","ALL","--security-opt","no-new-privileges","--cpus","0.25","--memory","128m",
                  "--pids-limit","32","--mount",f"type=volume,source={vol},target=/openmeld-output,volume-nocopy",
                  "--entrypoint","python",image,"-I","-c"]
            r=await asyncio.to_thread(d._docker,*args,"from pathlib import Path;Path('/openmeld-output/x.bin').write_bytes(b'x'*2097152)",timeout=20,capturar=True)
            assert r["codigo"]!=0,r
            info=await scratch.collect(d._docker,keeper,dest,["x.bin"],2*1024**2,2*1024**2,10)
            assert info["bytes"]==1048576 and (dest/"x.bin").stat().st_size==1048576,info
            await asyncio.to_thread(d._docker,*args,"import os;os.symlink('/etc/passwd','/openmeld-output/link')",timeout=20)
            try:await scratch.collect(d._docker,keeper,dest,["x.bin","link"],2*1024**2,2*1024**2,10)
            except (RuntimeError,ValueError):pass
            else:raise AssertionError("symbolic link output accepted")
        assert not d._docker("volume","ls","-q","--filter","name=^"+vol+"$",timeout=15)
    print("PASS real tmpfs hard quota, pre-copy link rejection and owned-resource cleanup",flush=True)

async def main():
    await unit()
    if "--docker" in sys.argv:
        await real()
        await scratch_real()

if __name__=="__main__":asyncio.run(main())
