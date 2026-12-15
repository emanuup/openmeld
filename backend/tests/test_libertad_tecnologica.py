"""Regression checks for extensible image policy and per-service resources.

Default run exercises real schema validators, not package installation.
--docker additionally pins the already-installed Python image and checks
the generated Compose contract against the local Docker capacity.
No AI, external downloads or scanner bypasses.
"""
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import runtime_docker as d, runtime_deps as deps, runtime_policy as p


def rejects(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("Invalid contract accepted")


def limit(cpus=3, memory=3072, pids=400, timeout=600, tmpfs=256):
    return dict(cpus=cpus, memoria_mib=memory, pids=pids,
                timeout_seg=timeout, tmpfs_mib=tmpfs)


def contract(image="python:3.12-alpine", expanded=False):
    s = {"nombre": "cli", "imagen": image, "comando": ["python", "-V"]}
    if expanded:
        s.update(recursos_build=limit(),
                 recursos_runtime=limit(2, 1536, 200, 600, 128))
    return {"servicios": [s], "entrada": "cli", "modo": "comando"}


def run():
    sha = "a" * 64
    other = "b" * 64
    with patch.dict(os.environ, {
        "OPENMELD_IMAGENES_PUBLICAS": "",
        "OPENMELD_MAX_CPUS": "4", "OPENMELD_MAX_RAM_MIB": "8192",
        "OPENMELD_MAX_PIDS": "1024", "OPENMELD_MAX_SEGUNDOS": "1800",
        "OPENMELD_MAX_TMPFS_MIB": "2048",
    }):
        for image in ("maven:3.9-eclipse-temurin-21-alpine", "gcc:14", "rust:1",
                      "mcr.microsoft.com/dotnet/sdk:8.0-alpine"):
            assert d.ContratoGeneral.model_validate(contract(image)).servicios
        assert p.normalize_image("docker.io/library/python:3.12") == "python:3.12"
        assert p.pull_ref("python:3.12") == "docker.io/library/python:3.12"
        for image in ("ghcr.io/unapproved/sdk:1", "evil.example.com/image:1",
                      "docker.io/library/evil/more:1", "https://mcr.microsoft.com/dotnet/sdk:1",
                      "python", "python@sha256:" + "z"*64,
                      "mcr.microsoft.com/dotnet/other:1"):
            rejects(lambda image=image: d.ContratoGeneral.model_validate(contract(image)))
        with patch.dict(os.environ, {"OPENMELD_IMAGENES_PUBLICAS": "ghcr.io/example/sdk"}):
            assert p.normalize_image("ghcr.io/example/sdk:1") == "ghcr.io/example/sdk:1"
            rejects(lambda: p.normalize_image("ghcr.io/example/other:1"))
        assert p.matching_digest("python:3.12", ["docker.io/library/python@sha256:"+sha]) == "python@sha256:"+sha
        rejects(lambda: p.matching_digest("python@sha256:"+sha, ["python@sha256:"+other]))
        rejects(lambda: p.matching_digest("python:3.12", ["node@sha256:"+sha]))
        legacy = d.ContratoGeneral.model_validate(contract()).model_dump()
        assert "recursos_build" not in legacy["servicios"][0]
        assert "recursos_runtime" not in legacy["servicios"][0]
        c = d.ContratoGeneral.model_validate(contract(expanded=True))
        s = c.servicios[0]
        assert p.limits(s, "build").timeout_seg == 600
        assert p.limits(s, "runtime").memoria_mib == 1536
        assert p.limits(s, "deps").cpus == 3
        assert p.compose_limits(p.limits(s, "runtime"))["mem_limit"] == "1536m"
        assert p.docker_flags(p.limits(s, "build")) == [
            "--cpus","3.0","--memory","3g","--pids-limit","400",
            "--tmpfs","/tmp:rw,nosuid,nodev,size=256m"]
        for bad in (limit(cpus=5), limit(memory=9000), limit(pids=1025),
                    limit(timeout=1801), limit(tmpfs=3073), limit(cpus=0)):
            x=contract()
            x["servicios"][0]["recursos_build"]=bad
            rejects(lambda x=x: d.ContratoGeneral.model_validate(x))
        p.validate_host(c.servicios,8,16*1024**3)
        rejects(lambda: p.validate_host(c.servicios,2,16*1024**3))
        rejects(lambda: p.validate_host(c.servicios,8,2*1024**3))
        assert {"services.gradle.org","downloads.gradle.org","center2.conan.io",
                "download.pytorch.org","deb.debian.org","archive.ubuntu.com"} <= deps.hosts_autorizados()
        # An unknown domain stays disallowed unless the local operator authorizes it.
        with patch.dict(os.environ, {"OPENMELD_REGISTROS": ""}):
            assert "example.org" not in deps.hosts_autorizados()
        with patch.dict(os.environ, {"OPENMELD_REGISTROS": "example.org"}):
            assert "example.org" in deps.hosts_autorizados()
    print("PASS policy: external publisher, exact authorized repo, digest, resource ceilings, legacy schema, registry policy", flush=True)
    if "--docker" in sys.argv:
        # Inspect first: do not pull an image that is missing.
        d._docker("image","inspect","python:3.12-alpine","--format","{{.Id}}",timeout=15)
        runtime=d.planificar(contract(expanded=True))
        compose=d._compose(runtime,False,portable=True)
        svc=compose["services"]["cli"]
        assert svc["read_only"] is True
        assert svc["cap_drop"] == ["ALL"]
        assert "no-new-privileges:true" in svc["security_opt"]
        assert compose["networks"]["private"]["internal"] is True
        assert svc["user"] == "1000:1000"
        assert svc["cpus"] == 2 and svc["mem_limit"] == "1536m"
        assert svc["pids_limit"] == 200
        assert "@sha256:" in svc["image"]
        assert "ports" not in svc
        print("PASS real Docker image pin and host capacity; portable Compose resources and isolation", flush=True)
        print(json.dumps({"image":runtime["imagenes"]["cli"],"resources":{k:svc[k] for k in ("cpus","mem_limit","pids_limit","tmpfs")}}),flush=True)


if __name__ == "__main__":
    run()
