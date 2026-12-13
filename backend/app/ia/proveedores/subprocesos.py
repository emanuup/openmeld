"""Subprocess support under Windows Uvicorn reload (SelectorEventLoop)."""
import asyncio
import os

async def ejecutar(factory):
    # Windows SelectorEventLoop does not implement subprocess transports.
    if os.name == "nt" and not isinstance(asyncio.get_running_loop(), asyncio.ProactorEventLoop):
        def worker():
            with asyncio.Runner(loop_factory=asyncio.ProactorEventLoop) as runner:
                return runner.run(factory())
        # Each coroutine owns bounded timeouts and process cleanup.
        return await asyncio.to_thread(worker)
    return await factory()
