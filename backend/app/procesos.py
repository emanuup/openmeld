"""Subprocess creation that works on every asyncio event loop.

``uvicorn --reload`` on Windows runs the server in a ``SelectorEventLoop``.
That loop cannot spawn processes: ``asyncio.create_subprocess_exec`` raises a
bare ``NotImplementedError``. Every scanner, AI CLI adapter, sandbox and preview
in this backend depends on it, so without this module they all fail at once.

``instalar()`` wraps ``asyncio.create_subprocess_exec``. Whenever the running
loop supports processes natively (Proactor on Windows, any loop elsewhere) the
native implementation is used untouched. Only on an unsupported loop a
thread-backed ``subprocess.Popen`` is used, exposing the subset of the
``asyncio.subprocess.Process`` API the backend relies on with the same
semantics: ``communicate``, ``wait``, ``kill``, ``terminate``, ``send_signal``,
``pid``, ``returncode`` and ``stdin``/``stdout``/``stderr`` streams.

Nothing here relaxes isolation: the same executable, arguments, environment and
working directory reach the child exactly as with the native implementation.
"""
import asyncio
import logging
import queue
import subprocess
import sys
import threading
import time

_LOG = logging.getLogger(__name__)
_nativo = asyncio.create_subprocess_exec
_LIMITE_PREDETERMINADO = 2 ** 16
_TROZO = 2 ** 16
# Output buffered ahead of a slow consumer before the reader thread pauses.
_MAX_PENDIENTE = 4 * 1024 * 1024
_avisado = False


def necesita_respaldo(bucle=None) -> bool:
    """True when this loop cannot create subprocesses (Windows, non-Proactor)."""
    if sys.platform != "win32":
        return False
    bucle = bucle or asyncio.get_running_loop()
    return not isinstance(bucle, asyncio.ProactorEventLoop)


def _entregar(bucle, funcion, *args) -> bool:
    try:
        bucle.call_soon_threadsafe(funcion, *args)
        return True
    except RuntimeError:  # loop already closed
        return False


def _resolver(futuro, error=None, valor=None) -> None:
    if futuro.done():
        return
    if error is not None:
        futuro.set_exception(error)
    else:
        futuro.set_result(valor)


def _bombear(tuberia, lector, bucle, parar) -> None:
    """Copy a child pipe into an asyncio StreamReader from a worker thread."""
    try:
        while True:
            trozo = tuberia.read1(_TROZO)
            if not trozo:
                break
            if not _entregar(bucle, lector.feed_data, trozo):
                return
            # Keep backpressure while the child is alive; once it exits, drain freely.
            while not parar.is_set() and len(getattr(lector, "_buffer", b"")) > _MAX_PENDIENTE:
                time.sleep(0.01)
    except (OSError, ValueError):
        pass
    finally:
        _entregar(bucle, lector.feed_eof)
        try:
            tuberia.close()
        except (OSError, ValueError):
            pass


class _Escritor:
    """Minimal asyncio.StreamWriter look-alike for a child's stdin."""

    def __init__(self, tuberia, bucle):
        self._tuberia = tuberia
        self._bucle = bucle
        self._cola = queue.SimpleQueue()
        self._error = None
        self._cerrando = False
        self._cerrado = bucle.create_future()
        threading.Thread(target=self._bucle_escritura, daemon=True, name="openmeld-stdin").start()

    def _bucle_escritura(self) -> None:
        try:
            while True:
                item = self._cola.get()
                if item is None:
                    break
                if isinstance(item, asyncio.Future):
                    _entregar(self._bucle, _resolver, item, self._error)
                    continue
                if self._error is not None:
                    continue
                try:
                    self._tuberia.write(item)
                    self._tuberia.flush()
                except (OSError, ValueError) as exc:
                    self._error = exc if isinstance(exc, BrokenPipeError) else BrokenPipeError(str(exc))
        finally:
            try:
                self._tuberia.close()
            except (OSError, ValueError):
                pass
            _entregar(self._bucle, _resolver, self._cerrado)

    def write(self, datos) -> None:
        if not self._cerrando:
            self._cola.put(bytes(datos))

    async def drain(self) -> None:
        if self._error is not None:
            raise self._error
        if self._cerrando:
            return
        futuro = self._bucle.create_future()
        self._cola.put(futuro)
        await futuro

    def close(self) -> None:
        if not self._cerrando:
            self._cerrando = True
            self._cola.put(None)

    write_eof = close

    def can_write_eof(self) -> bool:
        return True

    def is_closing(self) -> bool:
        return self._cerrando

    async def wait_closed(self) -> None:
        await asyncio.shield(self._cerrado)


class _Proceso:
    """Thread-backed stand-in for asyncio.subprocess.Process."""

    def __init__(self, popen, bucle, limite):
        self._popen = popen
        self._bucle = bucle
        self._parar = threading.Event()
        self._terminado = bucle.create_future()
        self.stdin = _Escritor(popen.stdin, bucle) if popen.stdin else None
        self.stdout = self._lector(popen.stdout, limite)
        self.stderr = self._lector(popen.stderr, limite)
        threading.Thread(target=self._esperar, daemon=True, name="openmeld-wait").start()

    def _lector(self, tuberia, limite):
        if tuberia is None:
            return None
        lector = asyncio.StreamReader(limit=limite, loop=self._bucle)
        threading.Thread(target=_bombear, args=(tuberia, lector, self._bucle, self._parar),
                         daemon=True, name="openmeld-pipe").start()
        return lector

    def _esperar(self) -> None:
        codigo = self._popen.wait()
        self._parar.set()
        _entregar(self._bucle, _resolver, self._terminado, None, codigo)

    @property
    def pid(self) -> int:
        return self._popen.pid

    @property
    def returncode(self):
        return self._popen.poll()

    async def wait(self):
        return await asyncio.shield(self._terminado)

    async def communicate(self, input=None):
        async def alimentar():
            try:
                self.stdin.write(input)
                await self.stdin.drain()
            except (BrokenPipeError, ConnectionResetError):
                pass  # same as asyncio: communicate() ignores a closed stdin
            self.stdin.close()

        async def leer(flujo):
            return None if flujo is None else await flujo.read()

        entrada = alimentar() if input is not None and self.stdin is not None else _nada()
        _, salida, errores = await asyncio.gather(entrada, leer(self.stdout), leer(self.stderr))
        await self.wait()
        return salida, errores

    def _comprobar(self) -> None:
        if self._popen.poll() is not None:
            raise ProcessLookupError()

    def send_signal(self, senal) -> None:
        self._comprobar()
        self._popen.send_signal(senal)

    def terminate(self) -> None:
        self._comprobar()
        self._popen.terminate()

    def kill(self) -> None:
        self._comprobar()
        self._popen.kill()

    def __repr__(self) -> str:
        return f"<openmeld Process pid={self.pid} returncode={self.returncode}>"


async def _nada():
    return None


async def crear_con_hilos(programa, *args, stdin=None, stdout=None, stderr=None,
                          limit=_LIMITE_PREDETERMINADO, **opciones):
    """Run ``programa`` with Popen and expose it through asyncio-compatible streams."""
    for prohibida in ("shell", "text", "universal_newlines", "encoding", "errors"):
        if opciones.get(prohibida):
            raise ValueError(f"{prohibida} no es compatible con create_subprocess_exec")
    bucle = asyncio.get_running_loop()
    popen = await asyncio.to_thread(
        lambda: subprocess.Popen([programa, *args], stdin=stdin, stdout=stdout, stderr=stderr, **opciones))
    return _Proceso(popen, bucle, limit)


async def create_subprocess_exec(programa, *args, **opciones):
    """Drop-in for asyncio.create_subprocess_exec that also works on a Selector loop."""
    global _avisado
    if necesita_respaldo():
        if not _avisado:
            _avisado = True
            _LOG.warning("El bucle de eventos no admite subprocesos (uvicorn --reload en Windows); "
                         "se usa el respaldo con hilos. Para evitarlo: uvicorn app.main:app --reload --loop none")
        return await crear_con_hilos(programa, *args, **opciones)
    return await _nativo(programa, *args, **opciones)


def instalar() -> None:
    """Idempotently route asyncio.create_subprocess_exec through the loop-aware wrapper."""
    if getattr(asyncio.create_subprocess_exec, "_openmeld", False):
        return
    create_subprocess_exec._openmeld = True
    asyncio.create_subprocess_exec = create_subprocess_exec
    asyncio.subprocess.create_subprocess_exec = create_subprocess_exec
