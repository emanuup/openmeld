"""Subprocesses must work on a Windows SelectorEventLoop (uvicorn --reload).

The native asyncio API raises NotImplementedError there, which silently turned
every mandatory scanner into a generic "could not complete" result. Only local,
synthetic child processes (this Python interpreter) are used.
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import procesos  # noqa: E402  (importing the package also installs the wrapper)
from app.validacion import preflight  # noqa: E402

PY = sys.executable
PIPE = asyncio.subprocess.PIPE
DEVNULL = asyncio.subprocess.DEVNULL


async def comprobar(crear, nombre):
    # communicate(): stdin -> stdout/stderr + exit code
    p = await crear(PY, "-c", "import sys; d=sys.stdin.buffer.read(); sys.stdout.buffer.write(d.upper()); "
                    "sys.stderr.write('err'); sys.exit(3)", stdin=PIPE, stdout=PIPE, stderr=PIPE)
    out, err = await asyncio.wait_for(p.communicate(b"hola"), 20)
    assert (out, err, p.returncode) == (b"HOLA", b"err", 3), (nombre, out, err, p.returncode)
    assert isinstance(p.pid, int) and p.pid > 0

    # Streams that were not piped come back as None, like asyncio.
    p = await crear(PY, "-c", "print('x')", stdin=DEVNULL, stdout=PIPE)
    out, err = await asyncio.wait_for(p.communicate(), 20)
    assert out.strip() == b"x" and err is None and await p.wait() == 0, nombre

    # stderr merged into stdout
    p = await crear(PY, "-c", "import sys; print('a'); sys.stderr.write('b')", stdout=PIPE, stderr=asyncio.subprocess.STDOUT)
    out, _ = await asyncio.wait_for(p.communicate(), 20)
    assert sorted(out.split()) == [b"a", b"b"], (nombre, out)

    # Line protocol over stdin/stdout (Codex/ACP style): write + drain + readline
    eco = ("import sys,json\nfor l in sys.stdin:\n print(json.dumps({'eco':json.loads(l)['n']}),flush=True)")
    p = await crear(PY, "-c", eco, stdin=PIPE, stdout=PIPE, stderr=DEVNULL)
    for n in (1, 2, 3):
        p.stdin.write(('{"n": %d}\n' % n).encode())
        await p.stdin.drain()
        linea = await asyncio.wait_for(p.stdout.readline(), 20)
        assert linea.strip() == ('{"eco": %d}' % n).encode(), (nombre, linea)
    p.stdin.close()
    assert await asyncio.wait_for(p.wait(), 20) == 0 and p.returncode == 0, nombre
    assert await p.stdout.read() == b""

    # Timeout, then kill; killing a finished process raises like asyncio does.
    p = await crear(PY, "-c", "import time; time.sleep(60)", stdout=PIPE)
    try:
        await asyncio.wait_for(p.communicate(), 0.5)
        raise AssertionError("expected a timeout")
    except asyncio.TimeoutError:
        pass
    assert p.returncode is None
    p.kill()
    assert await asyncio.wait_for(p.wait(), 20) != 0 and p.returncode is not None, nombre
    try:
        p.kill()
        raise AssertionError("kill() on a finished process must raise")
    except ProcessLookupError:
        pass

    # cwd and env reach the child unchanged
    with tempfile.TemporaryDirectory(prefix="openmeld-qa-proc-") as d:
        env = {**os.environ, "OPENMELD_QA_VAR": "valor"}
        p = await crear(PY, "-c", "import os;print(os.getcwd());print(os.environ['OPENMELD_QA_VAR'])",
                        cwd=Path(d), env=env, stdout=PIPE)
        out, _ = await asyncio.wait_for(p.communicate(), 20)
        cwd_hijo, var = out.decode().split()
        assert Path(cwd_hijo).resolve() == Path(d).resolve() and var == "valor", (nombre, out)

    # Launch errors are the same OS errors as the native API
    try:
        await crear(str(Path(tempfile.gettempdir()) / "no-existe-openmeld.exe"))
        raise AssertionError("expected FileNotFoundError")
    except (FileNotFoundError, OSError):
        pass

    # Large output exceeds the read-ahead bound without losing data
    p = await crear(PY, "-c", "import sys; sys.stdout.buffer.write(b'z'*(12*1024*1024))", stdout=PIPE)
    out, _ = await asyncio.wait_for(p.communicate(), 60)
    assert len(out) == 12 * 1024 * 1024 and set(out[:1000]) == {ord('z')}, (nombre, len(out))


async def principal():
    bucle = asyncio.get_running_loop()
    print("loop:", type(bucle).__name__)
    # 1) The thread-backed implementation behaves like asyncio on any loop.
    await comprobar(procesos.crear_con_hilos, "hilos")
    # 2) The installed wrapper behaves like asyncio on this loop, whichever path it picks.
    assert asyncio.create_subprocess_exec is procesos.create_subprocess_exec
    await comprobar(asyncio.create_subprocess_exec, "instalado")
    # 3) The scanner runner now returns real output instead of raising.
    with tempfile.TemporaryDirectory(prefix="openmeld-qa-run-") as d:
        codigo, salida = await preflight._run(PY, ["-c", "print('listo')"], Path(d), 20)
    assert (codigo, salida.strip()) == (0, "listo"), (codigo, salida)
    return bucle


def ejecutar(fabrica):
    bucle = fabrica()
    asyncio.set_event_loop(bucle)
    try:
        return bucle.run_until_complete(principal())
    finally:
        asyncio.set_event_loop(None)
        bucle.close()


if os.name == "nt":
    # Reproduce the bug first: the native API really fails on a Selector loop.
    async def nativo():
        try:
            await procesos._nativo(PY, "-c", "pass")
        except NotImplementedError:
            return True
        return False
    selector = asyncio.SelectorEventLoop()
    try:
        assert selector.run_until_complete(nativo()), "the native API should fail on a Selector loop"
        assert selector.run_until_complete(asyncio.sleep(0, procesos.necesita_respaldo(selector))) is True
    finally:
        selector.close()
    ejecutar(asyncio.SelectorEventLoop)
    ejecutar(asyncio.ProactorEventLoop)
    assert procesos.necesita_respaldo(asyncio.SelectorEventLoop()) and not procesos.necesita_respaldo(asyncio.ProactorEventLoop())
else:
    ejecutar(asyncio.new_event_loop)
    assert not procesos.necesita_respaldo(asyncio.new_event_loop())
print("PASS: subprocesses work on Selector and Proactor loops with asyncio-compatible semantics.")
