"""Local Codex: reuse native authentication with explicit OpenMeld consent."""
import asyncio
import hashlib
import json
import os
import platform
import shutil
import subprocess
from pydantic import ValidationError
from pathlib import Path

from .codex import Codex
from .codex_seguro import revisar, LIMITES
from .base import instruccion_esquema, ErrorEjecucionCLI
from .subprocesos import ejecutar
from .. import sesiones
from . import vinculo_cli

def extraer_final(path,schema):
    """Validate one final answer in the private invocation directory."""
    import re
    if not path.is_file() or path.stat().st_size>2*1024*1024:
        raise ValueError("Respuesta final ausente o demasiado grande.")
    texto=path.read_text(encoding="utf-8").strip()
    fence=re.fullmatch(r"```(?:json)?\s*(.*?)\s*```",texto,re.S|re.I)
    if fence:texto=fence.group(1)
    obj=schema.model_validate_json(texto)
    tokens=max(1,len(texto)//4)
    return obj,tokens,tokens


class CodexLocal(Codex):
    SISTEMAS = ("nt",)
    _terminales = {}

    def estado_login(self, sid):
        p = self._terminales.get(sid)
        return p.poll() if p is not None else None

    def binario(self):
        from .catalogo_cli import ejecutable
        exe=ejecutable("codex")
        return exe if exe and (os.name != "nt" or Path(exe).suffix.lower()==".exe") else None

    def disponible(self):
        try:return os.name == "nt" and os.getenv("OPENFORGE_LOCAL") == "1" and bool(self.binario())
        except (OSError,ValueError,RuntimeError):return False

    def home_nativo(self):
        return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()

    def _permiso(self, sid):
        return sesiones.home(sid, self.ID) / ".openmeld-codex-native"

    def cuenta_compartida(self, sid):
        return self._permiso(sid).is_file()

    def entorno(self, sid, nativa=None):
        env = super().entorno(sid)
        Path(env["CODEX_HOME"]).mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            for k in ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP"):
                if k in os.environ:
                    env[k] = os.environ[k]
            env["USERPROFILE"] = env["HOME"]
            for k, path in (("APPDATA", "AppData/Roaming"), ("LOCALAPPDATA", "AppData/Local")):
                folder = Path(env["HOME"]) / path
                folder.mkdir(parents=True, exist_ok=True)
                env[k] = str(folder)
        if nativa is None:
            nativa = self.cuenta_compartida(sid)
        if nativa:
            env["CODEX_HOME"] = str(self.home_nativo())
        return env

    async def sesion_nativa(self, sid):
        if not self.disponible() or not self.home_nativo().is_dir():
            return False
        return await ejecutar(lambda: self._status(sid, True))

    async def _identidad_nativa(self, sid):
        from .identidad_codex import consultar
        return await consultar(self, sid, nativa=True)

    @staticmethod
    def _huella(datos):
        if not datos or datos.get("tipo") != "chatgpt" or not datos.get("correo"):
            return None
        return hashlib.sha256(json.dumps([datos["correo"], datos.get("workspace"), datos.get("plan")], ensure_ascii=True).encode()).hexdigest()

    async def iniciar(self, sid, dispositivo=False):
        if not self.disponible():
            raise RuntimeError("Instala Codex CLI en este equipo y actualiza la lista.")
        if await self.conectado(sid):
            return {"conectado": True}
        if not dispositivo and await self.sesion_nativa(sid):
            await asyncio.to_thread(revisar, self.binario(), self.home_nativo())
            datos = await self._identidad_nativa(sid)
            huella = self._huella(datos)
            if not huella:
                raise RuntimeError("Codex tiene una sesión local, pero no pudimos verificar su identidad. No se iniciará otra sesión automáticamente.")
            self._permiso(sid).write_text(huella, encoding="ascii")
            sesiones.tocar(sid, self.ID)
            return {"conectado": True}
        if self.cuenta_compartida(sid):
            raise RuntimeError("La cuenta local ya no está disponible. Desconéctala de OpenMeld antes de conectar otra.")
        anterior = self._terminales.get(sid)
        if anterior is not None and anterior.poll() is None:
            return {"terminal": True, "pide_codigo": False}
        for k, proceso in list(self._terminales.items()):
            if k != sid and proceso.poll() is not None:
                self._terminales.pop(k, None)
        if len(self._terminales) >= 32 and sid not in self._terminales:
            raise RuntimeError("Hay demasiadas autorizaciones activas.")
        h = sesiones.home(sid, self.ID)
        try:
            env = self.entorno(sid, nativa=False)
            env.pop("NO_BROWSER", None)
            argv = [self.binario(), "-c", 'cli_auth_credentials_store="file"', "login"]
            if dispositivo:
                argv.append("--device-auth")
            self._terminales[sid] = subprocess.Popen(argv, env=env, cwd=str(h),
                             creationflags=subprocess.CREATE_NEW_CONSOLE)
        except OSError:
            raise RuntimeError("No se pudo abrir la terminal de Codex.") from None
        sesiones.tocar(sid, self.ID)
        return {"terminal": True, "pide_codigo": False}

    async def _hay_credenciales(self, sid):
        if self.cuenta_compartida(sid):
            try:
                await asyncio.to_thread(revisar, self.binario(), self.home_nativo())
                if not await self.sesion_nativa(sid):
                    return False
                datos = await self._identidad_nativa(sid)
                huella = self._huella(datos)
                return bool(huella and huella == self._permiso(sid).read_text(encoding="ascii"))
            except (OSError, RuntimeError, ValueError, asyncio.TimeoutError):
                return False
        return await ejecutar(lambda: self._status(sid, False))

    async def _status(self, sid, nativa):
        if not self.disponible():
            return False
        flags = [] if nativa else ["-c", 'cli_auth_credentials_store="file"']
        p = await asyncio.create_subprocess_exec(self.binario(), *flags, "login", "status",
            env=self.entorno(sid, nativa=nativa), cwd=str(sesiones.home(sid, self.ID)),
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        try:
            return await asyncio.wait_for(p.wait(), 5) == 0
        except asyncio.TimeoutError:
            return False
        finally:
            if p.returncode is None:
                p.kill()
                await p.wait()

    async def desconectar(self, sid):
        # Never log out the user's normal Codex account.
        self._permiso(sid).unlink(missing_ok=True)
        self._matar_login(sid)
        proceso = self._terminales.pop(sid, None)
        if proceso is not None and proceso.poll() is None:
            proceso.terminate()
            try:
                await asyncio.to_thread(proceso.wait, timeout=3)
            except subprocess.TimeoutExpired:
                proceso.kill()
                await asyncio.to_thread(proceso.wait)
        sesiones.borrar(sid, self.ID)

    async def revision_conexion(self, sid):
        if not self.disponible():
            return None
        from .identidad_codex import consultar
        path = sesiones.home(sid, self.ID) / ".openmeld-vinculo"
        d = vinculo_cli.leer(path)
        nativa = self.cuenta_compartida(sid)
        home = self.home_nativo() if nativa else Path(self.entorno(sid,False)["CODEX_HOME"])
        try:
            exe=self.binario()
            await asyncio.to_thread(revisar,exe,home)
            from .codex_seguro import moderno
            if not await asyncio.to_thread(moderno,exe) and not await ejecutar(lambda: self._status(sid,nativa)): return None
            datos = await consultar(self,sid,nativa=nativa)
            huella = self._huella(datos)
            if not huella or nativa != self.cuenta_compartida(sid): return None
            if nativa and self._permiso(sid).read_text(encoding="ascii") != huella: return None
            if d is None:
                if path.exists(): return None
                d = vinculo_cli.nueva(path)
            return vinculo_cli.comprobar(path,d,datos,permitir_sellado=True)
        except (OSError,RuntimeError,ValueError,asyncio.TimeoutError):
            return None

    async def modelo_configurado(self, sid):
        import tomllib
        home = self.home_nativo() if self.cuenta_compartida(sid) else Path(self.entorno(sid)["CODEX_HOME"])
        def leer():
            path=home/"config.toml"
            if not path.is_file(): return None
            if path.stat().st_size>1024*1024: raise RuntimeError("Configuración Codex no verificable.")
            c=tomllib.loads(path.read_text(encoding="utf-8"))
            if c.get("profile") or c.get("profiles"): return None
            value=c.get("model")
            return value if isinstance(value,str) else None
        return await asyncio.to_thread(leer)

    async def modelos(self, sid):
        from .identidad_codex import modelos
        return await modelos(self,sid)

    def bloqueo_modelo(self, modelo):
        from .codex_seguro import moderno,modelo_revisado
        try:
            if moderno(self.binario()):return None
        except (OSError,ValueError,RuntimeError,TimeoutError,TypeError):
            return "La CLI instalada requiere una comprobación de compatibilidad."
        if not modelo_revisado(modelo):
            return "Requiere revisión de compatibilidad con esta versión de Codex."
        return None

    async def bloqueo_ejecucion(self, sid, modelo=None):
        home = self.home_nativo() if self.cuenta_compartida(sid) else Path(self.entorno(sid,False)["CODEX_HOME"])
        try:
            await asyncio.to_thread(revisar, self.binario(), home, True, modelo)
        except RuntimeError as exc:
            return str(exc)
        return None

    async def estructurado(self, sid, system, prompt, schema, max_tokens, modelo=None):
        bloqueo = await self.bloqueo_ejecucion(sid, modelo)
        if bloqueo:
            raise RuntimeError(bloqueo)
        from .codex_seguro import moderno
        exe=self.binario()
        if await asyncio.to_thread(moderno,exe):
            return await self._ejecutar_moderno(exe,sid,system,prompt,schema,modelo)
        return await super().estructurado(sid, system, prompt, schema, max_tokens, modelo=modelo)

    async def _ejecutar_moderno(self,exe,sid,system,prompt,schema,modelo):
        # The same verified executable supplies the live catalogue and runs
        # the selected model. A change in consent or version aborts the call.
        import tempfile
        from .codex_seguro import _firma
        firma=_firma(exe)
        from .codex_protocolo import flags_restringidos
        from .base import TIMEOUT_LLAMADA,_CUPO
        from . import canal
        turno=canal.actual(self,sid,modelo,exe)
        if turno:
            # Already validated by the manager *in this call*. Keep the
            # same fresh revision and final pre-execution identity check.
            revision=turno.revision
        else:
            revision=await self.revision_conexion(sid)
            if not revision:raise PermissionError("Conecta primero Codex.")
            filas=await self.modelos(sid)
            modelo=modelo or await self.modelo_configurado(sid)
            if not modelo or not any(r.get("model")==modelo and not r.get("hidden") for r in filas or []):
                raise ValueError("Selecciona un modelo del catalogo actual de Codex.")
        env=self.entorno(sid)
        flags=flags_restringidos(env,True)
        if not self.cuenta_compartida(sid):flags.extend(["-c",'cli_auth_credentials_store="file"'])
        texto=system+"\n\n"+prompt+instruccion_esquema(schema)+"\nNo uses herramientas. Responde solo JSON."
        async def invocar():
            # An empty working directory prevents the model from accessing
            # the native credential store through the allowed workspace.
            with tempfile.TemporaryDirectory(prefix="openmeld-codex-run-",ignore_cleanup_errors=True) as d:
                # OpenAI structured outputs require closed objects. Preserve
                # arbitrary-key maps via the existing prompt/local validator.
                formato=schema.model_json_schema()
                def cerrar(obj):
                    if isinstance(obj,list):return all([cerrar(v) for v in obj])
                    if not isinstance(obj,dict):return True
                    obj.pop("default",None)
                    if obj.get("type")=="object":
                        props=obj.get("properties")
                        if not isinstance(props,dict) or isinstance(obj.get("additionalProperties"),dict):return False
                        obj["additionalProperties"]=False
                        obj["required"]=list(props)
                    hijos=[]
                    for clave in ("properties","$defs","definitions"):
                        if isinstance(obj.get(clave),dict):hijos.extend(obj[clave].values())
                    hijos.extend(obj[k] for k in ("anyOf","oneOf","allOf","items","prefixItems","not") if k in obj)
                    return all(cerrar(v) for v in hijos)
                opciones=[]
                if cerrar(formato):
                    ruta=Path(d)/"schema.json"
                    ruta.write_text(json.dumps(formato),encoding="utf-8")
                    opciones=["--output-schema",str(ruta)]
                final=Path(d)/"final.json"
                argv=[exe,*flags,"exec","--json","--ephemeral","--skip-git-repo-check",*opciones,"--output-last-message",str(final),"--model",modelo,"-"]
                p=await asyncio.create_subprocess_exec(*argv,env=env,cwd=d,stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
                try:
                    out,err=await asyncio.wait_for(p.communicate(texto.encode("utf-8")),TIMEOUT_LLAMADA)
                    if p.returncode:
                        # Synthetic diagnostic: classify known errors without
                        # exposing account data, prompts or raw process logs.
                        diagnostico=(err+out).decode("utf-8","replace").lower()
                        causas=[tag for tag,patrones in {
                            "esquema":("invalid schema","additionalproperties","response_format","output schema"),
                            "autenticacion":("unauthorized","not logged in","authentication","401"),
                            "modelo":("model not found","not supported","model_not_found"),
                            "cuota":("rate limit","quota","usage limit","429"),
                            "sandbox":("sandbox","permission profile","mxc"),
                            "argumentos":("unexpected argument","invalid value","unrecognized option"),
                            "red":("connection refused","failed to connect","network error","dns","stream disconnected"),
                        }.items() if any(s in diagnostico for s in patrones)]
                        raise ErrorEjecucionCLI(causas)
                    try:
                        # Only the CLI final answer is authoritative, never a tool event.
                        return extraer_final(final,schema)
                    except (ValidationError,ValueError,KeyError,RuntimeError,TypeError):
                        # A successful CLI exit does not guarantee a usable decision.
                        # Never expose the response or repair/accept invalid fields.
                        raise ErrorEjecucionCLI(("esquema",)) from None
                finally:
                    if p.returncode is None:p.kill();await p.wait()
        async with _CUPO:
            if turno:canal.actual(self,sid,modelo,exe)
            if await self.revision_conexion(sid)!=revision or self.binario()!=exe or _firma(exe)!=firma:
                raise PermissionError("Cambió la cuenta o versión de Codex. Actualiza el selector.")
            from ..telemetria import medir
            with medir("proceso_inferencia"):
                return await ejecutar(invocar)

    def comando(self, system, prompt, schema, max_tokens, modelo=None):
        texto = system + "\n\n" + prompt + instruccion_esquema(schema) + "\nNo uses herramientas. Responde solo JSON."
        from .codex_seguro import moderno
        exe=self.binario()
        if moderno(exe):
            raise RuntimeError("La versión de Codex cambió; vuelve a consultar el modelo.")
        return [exe, *LIMITES, "exec", "--json", "--skip-git-repo-check", "--sandbox", "read-only", *(["--model",modelo] if modelo else []), "-"], texto
