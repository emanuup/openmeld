"""Local Antigravity CLI: official ACP auth probe and restricted structured output.

Antigravity can share its OS keyring with other Google surfaces. Consent is
per OpenMeld browser session; disconnect never logs out the shared account.
"""
import asyncio
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .base import ProveedorCLI, _CUPO, ErrorEjecucionCLI, TIMEOUT_LLAMADA
from .. import diagnostico
from .subprocesos import ejecutar
from .. import sesiones
from . import vinculo_cli

_DENY = ["read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)",
         "download_url(*)", "command(*)", "unsandboxed(*)", "mcp(*)"]
_SETTINGS = {"agentMode": "plan", "toolPermission": "strict",
             "allowNonWorkspaceAccess": False, "enableTerminalSandbox": True,
             "useG1Credits": False, "historySize": 0,
             "permissions": {"allow": [], "ask": [], "deny": _DENY}}

class AntigravityLocal(ProveedorCLI):
    ID = "antigravity"
    ACP_CATALOGO = True
    NOMBRE = "Google Antigravity CLI"
    BIN = "agy"
    RIESGO = "medio"
    SOLO_LOCAL = True
    SISTEMAS = ("nt",)

    def cuenta_compartida(self,sid):
        return True

    def __init__(self):
        self._terminales = {}
        self._cache = {}

    def binario(self):
        from .catalogo_cli import ejecutable
        return ejecutable("antigravity")

    def disponible(self):
        return os.name == "nt" and os.getenv("OPENFORGE_LOCAL") == "1" and bool(self.binario())

    def _raiz(self, sid):
        return sesiones.home(sid, self.ID)

    def _permiso(self, sid):
        return self._raiz(sid) / ".openmeld-autorizado"

    def _workspace(self, sid):
        p = self._raiz(sid) / "workspace"
        p.mkdir(exist_ok=True)
        return p

    def entorno(self, sid):
        env = super().entorno(sid)
        for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP"):
            if k in os.environ:
                env[k] = os.environ[k]
        env["USERPROFILE"] = env["HOME"]
        for k, nombre in (("APPDATA", "AppData/Roaming"), ("LOCALAPPDATA", "AppData/Local")):
            p = Path(env["HOME"]) / nombre
            p.mkdir(parents=True, exist_ok=True)
            env[k] = str(p)
        env.pop("NO_BROWSER", None)
        return env

    async def _sondear(self, sid):
        return await ejecutar(lambda: self._sondear_impl(sid))

    async def _sesion_acp(self,sid):
        from .acp_catalogo import sesion
        return await sesion([self.binario(),"acp","--sandbox","--disable-telemetry"],
                            self.entorno(sid),self._workspace(sid))

    async def _sondear_impl(self, sid):
        """ACP session/new is an auth check, not a model prompt."""
        return await self._sesion_acp(sid) is not None

    def _vinculo(self,sid):
        return self._raiz(sid)/".openmeld-vinculo"

    async def _revision_identidad(self,sid,d,permitir_sellado=False):
        from .identidad_agy import consultar
        datos=await consultar(self,sid)
        if not datos and self._permiso(sid).is_file() and vinculo_cli.leer(self._vinculo(sid))==d:
            await asyncio.sleep(0.5)
            datos=await consultar(self,sid)
        if not self._permiso(sid).is_file(): return None
        return vinculo_cli.comprobar(self._vinculo(sid),d,datos,permitir_sellado)

    async def conectado(self, sid):
        if not self.disponible() or not self._permiso(sid).is_file():
            return False
        # Legacy empty consent markers require one explicit confirmation;
        # no native login is opened if the same authorized session works.
        d=vinculo_cli.leer(self._vinculo(sid))
        if d is None: return False
        cached = self._cache.get(sid)
        if d["huella"] and cached and cached[2]==d["revision"] and time.monotonic() - cached[0] < 10:
            return cached[1]
        try:
            ok = await self._sondear(sid)
            if ok:
                ok=bool(await self._revision_identidad(sid,d,permitir_sellado=True))
        except (OSError, RuntimeError, ValueError, asyncio.TimeoutError):
            ok = False
        if len(self._cache) >= 128:
            self._cache.clear()
        self._cache[sid] = (time.monotonic(),ok,d["revision"])
        if ok:
            sesiones.tocar(sid,self.ID)
        return ok

    async def revision_conexion(self,sid):
        if not self.disponible() or not self._permiso(sid).is_file():
            return None
        d=vinculo_cli.leer(self._vinculo(sid))
        if not d or not d["huella"]: return None
        cached = self._cache.get(sid)
        if cached and cached[1] and cached[2]==d["revision"] and time.monotonic() - cached[0] < 15:
            return d["revision"]
        try:
            rev = await self._revision_identidad(sid,d)
            if rev == d["revision"]:
                self._cache[sid] = (time.monotonic(), True, d["revision"])
            return rev
        except (OSError,RuntimeError,ValueError,asyncio.TimeoutError):
            return None

    async def iniciar(self, sid, solo_existente=False):
        if not self.disponible():
            raise RuntimeError("Antigravity CLI no está disponible en este equipo.")
        d=vinculo_cli.leer(self._vinculo(sid))
        if not self._permiso(sid).is_file() or not d:
            self._permiso(sid).touch()
            d=vinculo_cli.nueva(self._vinculo(sid))
        self._cache.pop(sid,None)
        if await self.conectado(sid):
            return {"conectado":True}
        if d["huella"]:
            raise RuntimeError("La cuenta de Antigravity cambió o no se puede verificar. Desconecta OpenMeld y autoriza la cuenta de nuevo.")
        # Do not open a redundant login when auth exists but identity is unavailable.
        if await self._sondear(sid):
            raise RuntimeError("Antigravity está autorizado, pero no pudimos verificar su identidad. Reintenta la comprobación.")
        if solo_existente:
            raise PermissionError("No hay cuenta nativa verificable; no se abre inicio de sesion.")
        anterior = self._terminales.get(sid)
        if anterior is not None and anterior.poll() is None:
            return {"terminal":True,"pide_codigo":False}
        for k, proceso in list(self._terminales.items()):
            if proceso.poll() is not None:
                self._terminales.pop(k,None)
        if len(self._terminales) >= 25:
            raise RuntimeError("Demasiadas autorizaciones activas.")
        try:
            self._terminales[sid] = subprocess.Popen(
                [self.binario(),"acp","--login"],
                env=self.entorno(sid),cwd=str(self._workspace(sid)),
                creationflags=subprocess.CREATE_NEW_CONSOLE)
        except OSError:
            self._permiso(sid).unlink(missing_ok=True)
            raise RuntimeError("No se pudo abrir la terminal oficial de Antigravity.") from None
        return {"terminal":True,"pide_codigo":False}

    def estado_login(self,sid):
        p = self._terminales.get(sid)
        return p.poll() if p is not None else None

    async def desconectar(self,sid):
        self._permiso(sid).unlink(missing_ok=True)
        self._vinculo(sid).unlink(missing_ok=True)
        self._cache.pop(sid,None)
        proceso = self._terminales.pop(sid,None)
        if proceso is not None and proceso.poll() is None:
            proceso.terminate()
            try:
                await asyncio.to_thread(proceso.wait,timeout=3)
            except subprocess.TimeoutExpired:
                proceso.kill()
                await asyncio.to_thread(proceso.wait)
        # Never call agy logout: the native keyring can be shared with the app.
        sesiones.borrar(sid,self.ID)

    async def modelos(self,sid):
        from .acp_catalogo import normalizar
        datos=await ejecutar(lambda:self._sesion_acp(sid))
        return normalizar(datos,preferir_variantes_legacy=True)

    async def modelo_configurado(self,sid):
        filas=await self.modelos(sid)
        return next((r["id"] for r in filas or [] if r.get("isConfigured")),None)

    def comando(self,system,prompt,schema,max_tokens,modelo=None):
        texto = system + "\n\n" + prompt + "\nDevuelve exclusivamente el objeto JSON solicitado, sin usar herramientas."
        return [self.binario(),*(["--model",modelo] if modelo else []),"--mode","plan","--sandbox","--settings",json.dumps(_SETTINGS),
                "--disable-slash-commands","--print-timeout","0s","--output-format","json",
                "--json-schema",json.dumps(schema.model_json_schema()),"--print",texto],None

    def extraer(self,salida,schema):
        d = json.loads(salida)
        if not isinstance(d,dict):
            raise ErrorEjecucionCLI(("esquema",))
        if d.get("denied_actions"):
            raise ErrorEjecucionCLI(("sandbox",))
        if d.get("status") != "SUCCESS":
            raise ErrorEjecucionCLI(diagnostico.cli_fallo(d.get("error"), d.get("message"), d.get("status")))
        # The documented agy envelope exposes the parsed result here. Free
        # text is not authoritative when structured_output is available.
        if d.get("structured_output") is not None:
            obj = schema.model_validate(d["structured_output"])
        else:
            respuesta = d.get("response")
            if isinstance(respuesta,str):
                texto = respuesta.strip()
                # A single complete fenced JSON document is equivalent to raw JSON.
                if texto.startswith("```") and texto.endswith("```"):
                    filas = texto.splitlines()
                    if len(filas)>=3 and filas[0].lower() in ("```json","```") and filas[-1]=="```":
                        texto = "\n".join(filas[1:-1])
                obj = schema.model_validate_json(texto)
            else:
                obj = schema.model_validate(respuesta)
        u = d.get("usage") or {}
        return obj,int(u.get("input_tokens") or 0),int(u.get("output_tokens") or 0)+int(u.get("thinking_tokens") or 0)

    async def estructurado(self,sid,system,prompt,schema,max_tokens,modelo=None):
        from . import canal
        argv,_ = self.comando(system,prompt,schema,max_tokens,modelo=modelo)
        async with _CUPO:
            # A manager-validated turn already checked the current catalogue.
            # Confirm the same account and executable immediately before dispatch,
            # without launching redundant interactive identity probes.
            turno = canal.actual(self,sid,modelo,argv[0])
            if turno is not None:
                await canal.confirmar(self,sid,modelo,argv[0])
            elif not await self.conectado(sid) or not await self.revision_conexion(sid):
                raise ErrorEjecucionCLI(("autenticacion",))
            from ..telemetria import medir
            with medir("proceso_inferencia"):
                return await ejecutar(lambda: self._inferir(sid,argv,schema))

    async def _inferir(self,sid,argv,schema):
        # agy supports file paths for --settings and --json-schema. Avoid
        # Windows command-line quoting and size issues with complex schemas.
        workspace = self._workspace(sid)
        with tempfile.TemporaryDirectory(prefix="turno-", dir=self._raiz(sid)) as d:
            ruta = Path(d)
            settings = ruta / "settings.json"
            formato = ruta / "schema.json"
            # Trust only the adapter's dedicated workspace, never the project.
            settings.write_text(json.dumps({**_SETTINGS, "trustedWorkspaces":[str(workspace)]}), encoding="utf-8")
            formato.write_text(json.dumps(schema.model_json_schema()), encoding="utf-8")
            cmd = list(argv)
            cmd[cmd.index("--settings")+1] = str(settings)
            cmd[cmd.index("--json-schema")+1] = str(formato)
            return await self._ejecutar_inferencia(sid,cmd,schema,workspace)

    async def _ejecutar_inferencia(self,sid,argv,schema,workspace):
        p = await asyncio.create_subprocess_exec(*argv,env=self.entorno(sid),
                cwd=str(workspace),stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        try:
            out,err = await asyncio.wait_for(p.communicate(),TIMEOUT_LLAMADA)
            if p.returncode != 0:
                raise ErrorEjecucionCLI(diagnostico.cli_fallo(err, out))
            return self.extraer(out.decode("utf-8"),schema)
        except asyncio.TimeoutError:
            raise ErrorEjecucionCLI(("timeout",)) from None
        except ErrorEjecucionCLI:
            raise
        except (ValueError,TypeError,KeyError,OSError) as exc:
            raise ErrorEjecucionCLI(diagnostico.clasificar(exc) or ("esquema",)) from None
        finally:
            if p.returncode is None:
                try:
                    p.kill()
                except ProcessLookupError:
                    pass
                await p.wait()
