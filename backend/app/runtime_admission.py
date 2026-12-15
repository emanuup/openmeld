"""Capacity admission for OpenMeld's local, single-worker Docker orchestrator.

Reservations cover the gap before a workload is visible in Docker. Already
running OpenMeld services are counted by their configured limits, not their
instantaneous usage. Unknown or unbounded limits fail closed. This does not
control containers belonging to other applications or other API processes.
"""
from __future__ import annotations

import asyncio
import math
import re
from contextlib import asynccontextmanager

from . import runtime_policy

_lock = asyncio.Lock()
_pending = {}


def active_limits(docker, replace_project=None, replace_token=None):
    # Only inspect resource fields of OpenMeld-managed containers. Do not read
    # container environments or any external project's configuration.
    rows = docker("ps", "--filter", "label=openmeld.managed=1", "--format",
                  '{{.ID}}|{{.Label "com.docker.compose.project"}}|{{.Label "openmeld.runtime"}}',
                  timeout=15).splitlines()
    ids = []
    for row in rows:
        fields = row.split("|")
        if len(fields) != 3 or not re.fullmatch(r"[a-f0-9]{12,64}", fields[0]):
            raise ValueError("Inventario de recursos Docker incompleto.")
        cid, project, token = fields
        if replace_project and project == replace_project:
            continue
        if replace_token and not project and token == replace_token:
            continue
        ids.append(cid)
    if not ids:
        return 0.0, 0
    raw = docker("inspect", "--format",
                 "{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}} {{.HostConfig.CpuQuota}} {{.HostConfig.CpuPeriod}}",
                 *ids, timeout=20).splitlines()
    if len(raw) != len(ids):
        raise ValueError("Inventario de recursos Docker incompleto.")
    cpu, mem = 0.0, 0
    for line in raw:
        values = line.split()
        if len(values) != 4 or not all(re.fullmatch(r"-?[0-9]+", x) for x in values):
            raise ValueError("Limites de contenedor no verificables.")
        nano, size, quota, period = map(int, values)
        limit = nano / 1_000_000_000 if nano > 0 else quota / period if quota > 0 and period > 0 else 0
        if limit <= 0 or size <= 0:
            raise ValueError("Existe un contenedor OpenMeld sin limites verificables.")
        cpu += limit
        mem += math.ceil(size / (1024 * 1024))
    return cpu, mem


def require_room(available, active, pending, requested):
    if any(not math.isfinite(x) or x < 0 for x in (*available,*active,*pending,*requested)):
        raise ValueError("Recursos no verificables.")
    if requested[0] <= 0 or requested[1] <= 0:
        raise ValueError("Reserva de recursos invalida.")
    if any(a + b + c > cap + 1e-9 for a,b,c,cap in zip(active,pending,requested,available)):
        free=tuple(max(0,cap-a-b) for cap,a,b in zip(available,active,pending))
        raise runtime_policy.CapacityError("admision",requested,free,
            temporary=all(x<=y+1e-9 for x,y in zip(requested,available)))


@asynccontextmanager
async def reserve(docker, requested, *, replace_project=None, replace_token=None, wait_seconds=0):
    owner = asyncio.current_task()
    # A nested call in the same task may use its existing reservation but
    # cannot silently enlarge it. Child tasks need independent reservations.
    if owner in _pending:
        existing = _pending[owner][0]
        if any(x > y for x,y in zip(requested,existing)):
            raise ValueError("Operacion excede la reserva de recursos vigente.")
        yield
        return
    key = replace_project or replace_token
    if not math.isfinite(wait_seconds) or wait_seconds<0:raise ValueError("Espera invalida.")
    clock=asyncio.get_running_loop().time
    deadline=clock()+wait_seconds
    while True:
        async with _lock:
            if key and any(k == key for _,k in _pending.values()):
                raise ValueError("Ya existe una operacion de inicio para este entorno.")
            available = runtime_policy.capacity(*(await asyncio.to_thread(runtime_policy.host_capacity,docker)))
            active = await asyncio.to_thread(active_limits,docker,replace_project,replace_token)
            pending = tuple(sum(r[i] for r,_ in _pending.values()) for i in range(2))
            try:require_room(available,active,pending,requested)
            except runtime_policy.CapacityError as exc:
                if not exc.temporary or clock()>=deadline:raise
            else:
                _pending[owner] = (requested,key)
                break
        # Never hold the admission lock while waiting for another project.
        await asyncio.sleep(min(.25,max(0,deadline-clock())))
    try:
        yield
    finally:
        async with _lock:
            _pending.pop(owner,None)


async def blocking(fn,*args,on_cancel=None,**kwargs):
    """Do not release a reservation or delete a mount while its bounded
    Docker client is still running in a worker thread."""
    task=asyncio.create_task(asyncio.to_thread(fn,*args,**kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        while not task.done():
            try:await asyncio.shield(task)
            except asyncio.CancelledError:continue
            except Exception:break
        if not task.cancelled() and task.exception() is None and on_cancel is not None:
            await asyncio.to_thread(on_cancel,task.result())
        raise


def general_demand(contract, phase):
    for s in contract.servicios:runtime_policy.validate_limits(runtime_policy.limits(s,phase))
    if contract.aprovisionamiento:runtime_policy.validate_limits(runtime_policy.helper_limits(contract))
    return runtime_policy.demand(contract.servicios,phase,
                                 proxy=contract.modo=="http",
                                 provision=bool(contract.aprovisionamiento),
                                 aux=runtime_policy.helper_limits(contract))
