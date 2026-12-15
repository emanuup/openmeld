"""Versioned editable delivery; never restore a build checkpoint over user files."""
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
from pathlib import Path
from . import workspace
from .validacion import preflight

_VERSION=re.compile(r"[A-Za-z0-9_-]{16}")
_OMITIR={"node_modules",".git","dist","dist-openforge","build","out",".cache","__pycache__",
         ".venv",".pytest_cache",".npm",".next",".turbo","coverage",".openmeld-runtime"}

def _version(version):
    if not isinstance(version,str) or not _VERSION.fullmatch(version):
        raise ValueError("Versión de entrega inválida.")
    return version

def _seguro(p):
    st=p.lstat()
    if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:
        raise ValueError("Ruta de entrega no segura.")
    return st

def _padres(p):
    for q in [p,*p.parents]:
        if q.exists() or q.is_symlink():
            if not stat.S_ISDIR(_seguro(q).st_mode):
                raise ValueError("Ruta de entrega no es una carpeta.")

def ruta(pid,version):
    p=workspace.proyecto(pid)/"entregas"/_version(version)
    _padres(p)
    if not p.is_dir():raise FileNotFoundError("No hay una carpeta de entrega.")
    if not p.resolve().is_relative_to(workspace.PROYECTOS.resolve()):
        raise ValueError("Ruta fuera del espacio de trabajo.")
    return p

def _privado(nombre):
    n=nombre.casefold()
    return ((n.startswith(".env") and n!=".env.example") or
            n in {".npmrc",".pypirc",".netrc","id_rsa","id_ed25519","credentials.json","secrets.json"} or
            n.endswith((".pem",".pfx",".p12",".key",".kdbx",".sqlite",".sqlite3",".db")))

def _copiar(origen,destino):
    preflight.arbol_seguro(origen,_OMITIR)
    def ignorar(_,nombres):
        return [n for n in nombres if n.casefold() in _OMITIR or _privado(n)]
    shutil.copytree(origen,destino,ignore=ignorar)

def crear(pid,version,origen,reporte,runtime=None,*,runtime_version=None,fuente_verificada=None,runtime_verificado=None):
    """Immutable publication operation: previously delivered versions are never overwritten."""
    version=_version(version)
    raiz=workspace.proyecto(pid)/"entregas"
    _padres(raiz)
    raiz.mkdir(parents=True,exist_ok=True)
    destino=raiz/version
    if destino.exists():
        raise ValueError("La versión ya tiene una carpeta entregada. No se sobrescribirá.")
    with tempfile.TemporaryDirectory(prefix=".entrega-",dir=raiz) as d:
        staging=Path(d)/"proyecto"
        _copiar(origen,staging)
        if fuente_verificada is not None:
            from . import trasplante as tr
            if tr.inventario_publicable(tr.inventario(staging))!=fuente_verificada:
                raise ValueError("La copia de entrega no coincide con el codigo comprobado.")
        (staging/"OPENFORGE_REPORTE.md").write_text(reporte,encoding="utf-8")
        docs=staging/"openmeld-docs"
        docs.mkdir(exist_ok=True)
        if runtime and runtime.get("perfil")=="docker-general-v1":
            from . import runtime_docker
            runtime_docker.exportar(staging,runtime,pid,runtime_version)
        elif runtime and runtime.get("perfil")=="node-postgres-v1":
            from . import runtime_multiservicio
            runtime_multiservicio.exportar(staging,runtime)
        elif runtime:
            from . import runtime_local,datos_locales
            datos_locales.validar(runtime["contrato"])
            if datos_locales.inspeccionar(staging)!=runtime["contrato"]:
                raise ValueError("Contrato de datos de la entrega cambió.")
            carpeta_runtime=docs/"runtime"
            carpeta_runtime.mkdir(exist_ok=True)
            shutil.copyfile(runtime_local._GATEWAY,carpeta_runtime/"gateway.cjs")
            (carpeta_runtime/"contract.json").write_text(json.dumps(runtime["contrato"],ensure_ascii=False,indent=2),encoding="utf-8")
            if fuente_verificada is not None:
                runtime_local.exportar_portable(staging,pid,runtime_version,runtime,runtime_verificado)
            (docs/"openmeld-project.json").write_text(json.dumps({"perfil":"registro-local-v1","imagen_local":runtime["imagen"],"acciones_build":[["npm","ci","--ignore-scripts"],["npm","--ignore-scripts","run","build"]],"gateway":"runtime/gateway.cjs","contrato":"runtime/contract.json","datos":"directorio separado, no incluido","puerto_interno":8080},ensure_ascii=False,indent=2),encoding="utf-8")
        (docs/"inicio.md").write_text(
            "# Continuar el proyecto\n\n"
            "Esta carpeta contiene código fuente de una versión comprobada de OpenMeld. "
            "No contiene las credenciales de OpenMeld ni los datos de ejecución.\n\n"
            "Consulta los requisitos, PRD, plan, procedencia y avisos de licencia en la documentación. "
            + ("Entorno Docker general: consulta openmeld-runtime/README.md para iniciar los servicios y conservar los volúmenes. " if runtime and runtime.get("perfil")=="docker-general-v1" else "Entorno Node y PostgreSQL: copia .env.openmeld.example a .env.openmeld, reemplaza el valor por una contraseña hexadecimal aleatoria y ejecuta `docker compose --env-file .env.openmeld -f compose.openmeld.yaml up --build -d`. Abre http://127.0.0.1:8080. Para detener, usa el mismo comando con down (sin --volumes para preservar datos). No reutilices secretos reales. El puerto de PostgreSQL permanece privado. El acceso externo y la autenticación no están certificados. " if runtime and runtime.get("perfil")=="node-postgres-v1" else "La aplicación de datos puede iniciarse y detenerse en OpenMeld; su estado se guarda fuera del código. Consulta openmeld-project.json y runtime/ para continuar con otra herramienta. No tiene autenticación y no se debe usar con datos sensibles. " if runtime else "El enlace local de OpenMeld es una vista previa mientras su servidor esté activo. ") +
            "Los cambios hechos aquí son independientes de la copia temporal de construcción.\n",
            encoding="utf-8")
        if not (staging/"AGENTS.md").exists() and (docs/"AGENTS.md").is_file():
            (staging/"AGENTS.md").write_text("# Contexto de la entrega\n\n- openmeld-docs/AGENTS.md\n- openmeld-docs/docs/requisitos.md\n- openmeld-docs/docs/plan-integracion.md\n- openmeld-docs/inicio.md\n",encoding="utf-8")
        preflight.arbol_seguro(staging)
        staging.rename(destino)
    return destino

def abrir(pid,version):
    p=ruta(pid,version)
    if os.name!="nt" or not hasattr(os,"startfile"):
        raise ValueError("Abrir carpeta está disponible en OpenMeld local para Windows.")
    os.startfile(str(p))
    return p
