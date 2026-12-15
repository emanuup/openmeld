"""Operator policy for the existing Docker runtime.

Image origins and resource ceilings are operator-owned, not editable by the
agent. The plan still pins every selected image and seals every requested
resource. No daemon access, host mounts, privileged flags or egress are added.
"""
from __future__ import annotations

import os
import re
import shutil

from pydantic import BaseModel, ConfigDict, Field, model_validator

_COMPONENT = r"[a-z0-9]+(?:(?:[._]|__|[-]+)[a-z0-9]+)*"
_HOST = r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*"
_REPO = re.compile(rf"(?:{_HOST}/)?{_COMPONENT}(?:/{_COMPONENT})*")
_REF = re.compile(rf"(?P<repo>{_REPO.pattern})(?P<version>:[A-Za-z0-9_][A-Za-z0-9_.-]{{0,127}}|@sha256:[a-f0-9]{{64}})")
# Known public publisher repositories. Additional exact repositories are
# authorized locally, not by the model and never via arbitrary registry URLs.
_PUBLIC = frozenset("mcr.microsoft.com/dotnet/" + n for n in (
    "sdk", "runtime", "aspnet", "runtime-deps",
))


def canonical_repo(name: str) -> str:
    if not isinstance(name, str) or len(name) > 255 or not _REPO.fullmatch(name):
        raise ValueError("Repositorio de imagen Docker no verificable.")
    parts = name.split("/")
    if len(parts) == 1:
        return "docker.io/library/" + name
    if "." not in parts[0]:
        return "docker.io/" + name
    if parts[0] == "docker.io" and len(parts) == 2:
        return "docker.io/library/" + parts[1]
    return name


def allowed_repos() -> set[str]:
    extra = os.getenv("OPENMELD_IMAGENES_PUBLICAS", "")
    return set(_PUBLIC) | {canonical_repo(x.strip()) for x in extra.split(",") if x.strip()}


def image_parts(value: str, *, authorize: bool = True) -> tuple[str, str]:
    m = _REF.fullmatch(value) if isinstance(value, str) else None
    if not m:
        raise ValueError("Imagen pública con etiqueta o digest explícito requerido.")
    repo = canonical_repo(m["repo"])
    # Reject Docker Hub nested paths masquerading as official library names.
    official = repo.startswith("docker.io/library/") and repo.count("/") == 2
    if authorize and not official and repo not in allowed_repos():
        raise ValueError("Origen de imagen no autorizado por la política local.")
    return repo, m["version"]


def normalize_image(value: str) -> str:
    repo, version = image_parts(value)
    if repo.startswith("docker.io/library/") and repo.count("/") == 2:
        return repo.rsplit("/", 1)[1] + version
    return repo + version


def pull_ref(value: str) -> str:
    repo, version = image_parts(value)
    return repo + version


def matching_digest(value: str, digests: list[str]) -> str:
    repo, version = image_parts(value)
    for ref in digests:
        try:
            actual, digest = image_parts(ref, authorize=False)
        except ValueError:
            continue
        if actual == repo and digest.startswith("@sha256:") and (
            not version.startswith("@") or version == digest
        ):
            return normalize_image(actual + digest)
    raise ValueError("Imagen sin procedencia y digest verificables.")


class Limites(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    cpus: float = Field(gt=0)
    memoria_mib: int = Field(gt=0)
    pids: int = Field(gt=0)
    timeout_seg: int = Field(gt=0)
    tmpfs_mib: int = Field(gt=0)

    @model_validator(mode="after")
    def validar(self):
        if self.tmpfs_mib > self.memoria_mib:
            raise ValueError("El tmpfs no puede superar la memoria autorizada.")
        return self


def _ceiling(name: str, default: int) -> int:
    try:
        value = int(os.getenv("OPENMELD_MAX_" + name, str(default)))
    except ValueError as exc:
        raise ValueError("Política local de recursos inválida: " + name) from exc
    if value < 1:
        raise ValueError("Política local de recursos inválida: " + name)
    return value


def resource_ceilings(cpus=None, memory_bytes=None):
    """No machine-specific product ceilings. Optional operator caps still apply.
    Null means no additional operator cap, not an unbounded Docker container.
    """
    names={"cpus":"CPUS","memoria_mib":"RAM_MIB","pids":"PIDS",
           "timeout_seg":"SEGUNDOS","tmpfs_mib":"TMPFS_MIB"}
    caps={k:_ceiling(n,1) if os.getenv("OPENMELD_MAX_"+n) is not None else None
          for k,n in names.items()}
    if cpus is not None and memory_bytes is not None:
        cpu,mem=capacity(cpus,memory_bytes)
        for key,value in (("cpus",cpu),("memoria_mib",mem),("tmpfs_mib",mem)):
            caps[key]=value if caps[key] is None else min(value,caps[key])
    return caps


def validate_limits(lim: Limites) -> Limites:
    for key, cap in resource_ceilings().items():
        if cap is not None and getattr(lim, key) > cap:
            raise ValueError("Recurso fuera de política local: " + key)
    return lim


def limits(service, phase: str) -> Limites:
    explicit = service.recursos_runtime if phase == "runtime" else service.recursos_build
    if explicit is not None:
        return validate_limits(explicit)
    if phase == "runtime":
        return Limites(cpus=1.0, memoria_mib=1024, pids=128, timeout_seg=300, tmpfs_mib=64)
    return Limites(cpus=2.0, memoria_mib=2048, pids=256, timeout_seg=300,
                   tmpfs_mib=128 if phase == "build" else 512)


def memory(value: int) -> str:
    return str(value // 1024) + "g" if value % 1024 == 0 else str(value) + "m"


def docker_flags(lim: Limites) -> list[str]:
    return ["--cpus", str(lim.cpus), "--memory", memory(lim.memoria_mib),
            "--pids-limit", str(lim.pids), "--tmpfs",
            "/tmp:rw,nosuid,nodev,size=" + str(lim.tmpfs_mib) + "m"]


def compose_limits(lim: Limites, paths=()) -> dict:
    return {"cpus": lim.cpus, "mem_limit": memory(lim.memoria_mib),
            "pids_limit": lim.pids, "tmpfs": [
                p + ":rw,nosuid,nodev,size=" + str(lim.tmpfs_mib) + "m"
                for p in dict.fromkeys(["/tmp", *paths])
            ]}


def capacity(cpus: int, memory_bytes: int):
    if type(cpus) is not int or type(memory_bytes) is not int or cpus < 1 or memory_bytes < 1:
        raise ValueError("Capacidad de Docker no verificable.")
    # Preserve the previous reserve on normal hosts, scale the margin on
    # small installations. These are Docker VM limits, not Windows totals.
    ram=memory_bytes//(1024*1024)
    return (cpus-1 if cpus>1 else .75), max(0,ram-min(1024,max(128,ram//4)))


def host_capacity(docker,timeout=15):
    values = docker("info", "--format", "{{.OSType}} {{.NCPU}} {{.MemTotal}}", timeout=timeout).split()
    if len(values) != 3 or values[0] != "linux" or not all(x.isdigit() for x in values[1:]):
        raise ValueError("Docker Linux disponible y capacidad verificable requeridos.")
    cpus, memory_bytes = map(int, values[1:])
    capacity(cpus, memory_bytes)
    return cpus, memory_bytes


class CapacityError(ValueError):
    def __init__(self, phase, requested, available, *, temporary=False):
        self.phase=phase; self.requested=tuple(requested); self.available=tuple(available)
        self.temporary=temporary
        super().__init__(f"Capacidad Docker {'ocupada temporalmente' if temporary else 'insuficiente'} ({phase}): "
                         f"solicitada {requested[0]:g} CPU / {requested[1]:g} MiB; "
                         f"disponible {available[0]:g} CPU / {available[1]:g} MiB. "
                         "Conserva el plan y ajusta recursos o retoma en un entorno compatible.")


def helper_limits(contract=None):
    raw=contract.get("recursos_aux") if isinstance(contract,dict) else getattr(contract,"recursos_aux",None)
    if raw is not None:return validate_limits(Limites.model_validate(raw))
    return Limites(cpus=2.0,memoria_mib=2048,pids=256,timeout_seg=300,tmpfs_mib=512)


def demand(services, phase: str, *, proxy=False, provision=False, aux=None):
    # Sequential acquisition/build: reserve the largest phase, not a sum
    # of jobs which do not actually execute concurrently.
    if phase == "runtime":
        run = [limits(s, "runtime") for s in services]
        cpu=sum(x.cpus for x in run)+(0.5 if proxy else 0)
        mem=sum(x.memoria_mib for x in run)+(128 if proxy else 0)
        # An already-running stack can be revalidated before a restart.
        # Account for the isolated cache-inventory helper as well.
        helper=aux or helper_limits()
        return (cpu+helper.cpus,mem+helper.memoria_mib) if provision else (cpu,mem)
    build = [limits(s, "build") for s in services]
    cpu, mem = max(x.cpus for x in build), max(x.memoria_mib for x in build)
    if provision:
        # Registry relay and fixed, isolated inventory/volume helper.
        helper=aux or helper_limits()
        return max(cpu+0.5,helper.cpus), max(mem+128,helper.memoria_mib)
    return cpu, mem


def ensure_disk(path, needed: int):
    if type(needed) is not int or needed<0:
        raise ValueError("Tamano de copia no verificable.")
    margin=_ceiling("RESERVA_DISCO_MIB",512)*1024**2
    if shutil.disk_usage(path).free<needed+margin:
        raise ValueError("Espacio libre insuficiente para la copia aislada.")


def validate_host(services, cpus: int, memory_bytes: int, *, proxy=False, provision=False, aux=None):
    """Validate the approved demand against the current Docker VM."""
    available = capacity(cpus, memory_bytes)
    for s in services:
        validate_limits(limits(s,"build"));validate_limits(limits(s,"runtime"))
    if provision:validate_limits(aux or helper_limits())
    for phase in ("runtime", "build"):
        requested=demand(services,phase,proxy=proxy,provision=provision,aux=aux)
        if any(x>y+1e-9 for x,y in zip(requested,available)):
            raise CapacityError(phase,requested,available)


def _smaller(lim,cpu,mem,caps):
    """Size an omitted (not explicitly requested) limit to an available budget."""
    cpu=min(lim.cpus,cpu,caps["cpus"] if caps["cpus"] is not None else cpu)
    mem=min(lim.memoria_mib,int(mem),caps["memoria_mib"] if caps["memoria_mib"] is not None else int(mem))
    cpu=int(cpu*1000+1e-9)/1000
    if cpu<.1 or mem<128:
        raise CapacityError("asignacion minima de servicio",(.1,128),(max(0,cpu),max(0,mem)))
    def bound(key):
        val=getattr(lim,key);cap=caps[key]
        return val if cap is None else min(val,cap)
    return Limites(cpus=cpu,memoria_mib=mem,pids=bound("pids"),timeout_seg=bound("timeout_seg"),
                   tmpfs_mib=min(mem,bound("tmpfs_mib")))


def adapt_contract(contract,cpus,memory_bytes):
    """Only before approval. Resolve missing defaults to explicit limits if
    necessary. Never silently shrink an explicit request or mutate a sealed plan.
    """
    caps=resource_ceilings(cpus,memory_bytes)
    cpu,mem=capacity(cpus,memory_bytes)
    proxy=contract.modo=="http"; provision=bool(contract.aprovisionamiento)
    services=contract.servicios
    helper=helper_limits(contract)
    try:
        validate_host(services,cpus,memory_bytes,proxy=proxy,provision=provision,aux=helper)
        return contract
    except ValueError:
        pass
    # The helper itself can be smaller on a small VM; reserve its actual
    # bounded resources in both admission and the portable recipe.
    if provision and contract.recursos_aux is None:
        helper=_smaller(helper,max(.1,cpu/4),max(128,mem//4),caps)
    hc,hm=(helper.cpus,helper.memoria_mib) if provision else (0,0)
    room_cpu=cpu-(.5 if proxy else 0)-hc
    room_mem=mem-(128 if proxy else 0)-hm
    explicit=[limits(s,"runtime") for s in services if s.recursos_runtime is not None]
    missing=sum(s.recursos_runtime is None for s in services)
    rem_cpu=room_cpu-sum(x.cpus for x in explicit)
    rem_mem=room_mem-sum(x.memoria_mib for x in explicit)
    values=contract.model_dump()
    for i,s in enumerate(services):
        if s.recursos_build is None:
            old=limits(s,"build")
            lim=_smaller(old,cpu-(.5 if provision else 0),mem-(128 if provision else 0),caps)
            if lim!=old:values["servicios"][i]["recursos_build"]=lim.model_dump()
        if s.recursos_runtime is None:
            old=limits(s,"runtime")
            lim=_smaller(old,rem_cpu/missing,rem_mem//missing,caps)
            if lim!=old:values["servicios"][i]["recursos_runtime"]=lim.model_dump()
    if provision and contract.recursos_aux is None and helper!=helper_limits():
        values["recursos_aux"]=helper.model_dump()
    result=type(contract).model_validate(values)
    validate_host(result.servicios,cpus,memory_bytes,proxy=proxy,provision=provision,aux=helper_limits(result))
    return result


def contention_wait():
    # Bounded wait for existing reservations only, not for impossible demand.
    try:value=float(os.getenv("OPENMELD_ESPERA_RECURSOS_SEG","30"))
    except ValueError as exc:raise ValueError("Espera de recursos invalida.") from exc
    import math
    if not math.isfinite(value) or value<0:raise ValueError("Espera de recursos invalida.")
    return value


def profile(docker,timeout=5):
    cpus,ram=host_capacity(docker,timeout)
    cpu,mem=capacity(cpus,ram)
    return {"disponible":True,"docker_os":"linux","cpus":cpus,"memoria_mib":ram//(1024*1024),
            "presupuesto":{"cpus":cpu,"memoria_mib":mem},
            "techos_recursos":resource_ceilings(cpus,ram),
            "gpu":"no_comprobada","nota":"Capacidad configurada de Docker; no equivale a RAM libre ni a GPU disponible."}
