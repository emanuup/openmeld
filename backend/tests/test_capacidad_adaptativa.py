"""Adaptive Docker policy: portable profiles, sealed requests and bounded wait.

Simulated capacity profiles are not physical machine certification.
The --docker flag additionally checks the current engine and actual limits.
No model inference, host modifications or new image downloads.
"""
import asyncio
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import runtime_policy as p,runtime_admission as a,runtime_docker as d
from test_dependencias_pip_portable import contract as dependency_contract

ENV=("OPENMELD_MAX_CPUS","OPENMELD_MAX_RAM_MIB","OPENMELD_MAX_PIDS","OPENMELD_MAX_SEGUNDOS","OPENMELD_MAX_TMPFS_MIB")

def info(cpus,ram):
    def fake(*args,timeout=15):
        if args[0]=="info":return f"linux {cpus} {ram*1024**2}"
        if args[0]=="ps":return ""
        raise AssertionError(args)
    return fake

def cli(n=1):
    return {"modo":"comando","entrada":"app0","servicios":[{"nombre":f"app{i}","imagen":"python:3.12-alpine","comando":["python","-V"]} for i in range(n)]}

def reject(fn):
    try:fn()
    except (ValueError,RuntimeError):return
    raise AssertionError("out-of-policy request accepted")

def profiles():
    for cpus,ram in [(1,1024),(2,2048),(4,8192),(16,32768),(32,65536)]:
        cap=p.profile(info(cpus,ram))
        assert cap["cpus"]==cpus and cap["memoria_mib"]==ram
        assert cap["gpu"]=="no_comprobada"
        raw=d.ContratoGeneral.model_validate(cli())
        before=raw.model_dump()
        fitted=p.adapt_contract(raw,cpus,ram*1024**2)
        p.validate_host(fitted.servicios,cpus,ram*1024**2)
        assert raw.model_dump()==before
        lim=p.limits(fitted.servicios[0],"build")
        assert lim.cpus>0 and lim.memoria_mib>0 and lim.timeout_seg>0
        print(f"PASS simulated Docker {cpus} CPU / {ram} MiB: build {lim.cpus} CPU / {lim.memoria_mib} MiB",flush=True)
    big=cli()
    big["servicios"][0]["recursos_build"]={"cpus":12,"memoria_mib":24576,"pids":1500,"timeout_seg":5400,"tmpfs_mib":3072}
    c=d.ContratoGeneral.model_validate(big)
    assert p.adapt_contract(c,32,64*1024**3).model_dump()==c.model_dump()
    reject(lambda:p.adapt_contract(c,4,8*1024**3))
    assert c.servicios[0].recursos_build.cpus==12
    with patch.dict(os.environ,{"OPENMELD_MAX_CPUS":"4","OPENMELD_MAX_RAM_MIB":"8192","OPENMELD_MAX_SEGUNDOS":"1800"}):
        reject(lambda:d.ContratoGeneral.model_validate(big))
        caps=p.resource_ceilings(32,64*1024**3)
        assert caps["cpus"]==4 and caps["memoria_mib"]==8192 and caps["timeout_seg"]==1800
    old=d.ContratoGeneral.model_validate(cli())
    assert p.adapt_contract(old,8,16*1024**3).model_dump()==old.model_dump()
    small=p.adapt_contract(d.ContratoGeneral.model_validate(dependency_contract()),2,2*1024**3)
    assert small.recursos_aux is not None and small.recursos_aux.memoria_mib<2048
    assert a.general_demand(small,"build")[0]<=1
    assert a.general_demand(small,"runtime")[1]<=1536
    assert p.limits(small.servicios[0],"build").cpus<=.5
    print("PASS 12 CPU / 24 GiB / 90 min explicit request on larger profile; operator caps; immutable original; adaptive dependencies",flush=True)
    return small

async def contention():
    fake=info(4,4096);entered=asyncio.Event();release=asyncio.Event();resumed=asyncio.Event()
    async def first():
        async with a.reserve(fake,(2.5,2048)):
            entered.set();await release.wait()
    async def second():
        async with a.reserve(fake,(1.0,1024),wait_seconds=2):
            resumed.set()
    one=asyncio.create_task(first())
    await entered.wait()
    two=asyncio.create_task(second())
    try:
        await asyncio.sleep(.1)
        assert not resumed.is_set()
        release.set()
        await asyncio.wait_for(two,2)
        assert resumed.is_set()
    finally:
        release.set()
        await one
        if not two.done():two.cancel()
    assert not a._pending
    # Impossible demand must not enter the wait loop.
    clock=asyncio.get_running_loop().time()
    try:
        async with a.reserve(fake,(12,32768),wait_seconds=30):raise AssertionError("overcommit")
    except p.CapacityError as exc:
        assert not exc.temporary and exc.requested==(12,32768)
    assert asyncio.get_running_loop().time()-clock<2
    print("PASS temporary contention automatically continues; impossible request returns immediately; reservations released",flush=True)

def real(small):
    # Only the already-installed, pinned image and the real daemon are used.
    d._docker("image","inspect","python:3.12-alpine","--format","{{.Id}}",timeout=15)
    rt=d.planificar(small.model_dump())
    comp=d._compose(rt,False,portable=True)
    lim=p.limits(small.servicios[0],"runtime")
    svc=comp["services"]["cli"]
    assert svc["cpus"]==lim.cpus and svc["mem_limit"]==p.memory(lim.memoria_mib)
    assert svc["read_only"] and svc["user"]=="1000:1000" and svc["cap_drop"]==["ALL"]
    assert comp["networks"]["private"]["internal"] is True
    print("PASS real Docker pin and constrained portable Compose: "+json.dumps({"actual":p.profile(d._docker),"simulated_plan":small.model_dump()["recursos_aux"],"runtime":lim.model_dump()}),flush=True)

if __name__=="__main__":
    # Test independent profiles without changing the operator environment.
    with patch.dict(os.environ,clear=False):
        for key in ENV:os.environ.pop(key,None)
        small=profiles()
        asyncio.run(contention())
        if "--docker" in sys.argv:real(small)
