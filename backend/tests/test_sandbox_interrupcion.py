"""Real Docker: a timeout or cancellation must not leave an executing container.

Uses an inert, uniquely marked Node process and a private temporary mount.
The test never stops unrelated containers, including on a failing baseline.
"""
import asyncio
import json
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_SANDBOX"] = "docker"
from app.validacion import sandbox
from app import runtime_local


def owned(marker):
    result = subprocess.run(["docker", "ps", "-a", "--no-trunc", "--format", "{{json .}}"],
                            capture_output=True, text=True, check=True, timeout=10)
    return [row["ID"] for line in result.stdout.splitlines()
            if marker in (row := json.loads(line)).get("Command", "")]


async def wait_started(marker, task):
    for _ in range(100):
        ids = await asyncio.to_thread(owned, marker)
        if ids:
            return
        if task.done():
            raise AssertionError("Container never started")
        await asyncio.sleep(.1)
    raise AssertionError("Container startup not confirmed")


async def case(kind, tmp):
    marker = "openmeld-qa-" + secrets.token_hex(12)
    task = asyncio.create_task(sandbox.ejecutar(
        ["node", "-e", "setTimeout(()=>{},120000)", marker],
        tmp, timeout=8 if kind == "timeout" else 60, red=False))
    try:
        await wait_started(marker, task)
        if kind == "cancel":
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            else:
                raise AssertionError("Cancellation did not propagate")
        else:
            r = await task
            assert r["codigo"] is None and "tiempo" in r["salida"], r
        for _ in range(15):
            if not await asyncio.to_thread(owned, marker):
                print("PASS", kind, "container removed", flush=True)
                return True
            await asyncio.sleep(.2)
        print("FAIL", kind, "owned container remained after interruption", flush=True)
        return False
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        for cid in await asyncio.to_thread(owned, marker):
            await asyncio.to_thread(subprocess.run, ["docker", "rm", "-f", cid],
                                    capture_output=True, check=True, timeout=20)


async def main():
    with tempfile.TemporaryDirectory(prefix="openmeld-qa-sandbox-") as tmp, sandbox.imagen_fijada(runtime_local.imagen()):
        results = [await case(kind, Path(tmp)) for kind in ("timeout", "cancel")]
    assert all(results), "An interrupted Docker sandbox must not leave containers"


if __name__ == "__main__":
    asyncio.run(main())
