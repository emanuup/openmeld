"""Local desktop origin must work on its dynamically assigned port.

The test uses a new isolated session and workspace, without model inference,
credentials, external requests or modifications to user projects.
"""
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

with tempfile.TemporaryDirectory(prefix="openmeld-origin-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp) / "db.json"),
                      OPENFORGE_SESIONES=str(Path(tmp) / "sessions"),
                      OPENFORGE_LOCAL="1", SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY="")
    import uvicorn
    from fastapi.testclient import TestClient
    from playwright.sync_api import sync_playwright
    from app.main import app

    sid = "qa_origin_fixture_12345"
    headers = {"X-Sesion": sid}
    route = "/api/conexiones/api-key"
    url = "http://127.0.0.1:49152"
    with TestClient(app, base_url=url, client=("127.0.0.1", 50000)) as c:
        assert c.get(route, headers={**headers, "Origin": url}).status_code == 200
        for origin in ("http://127.0.0.1:49153", "http://localhost:49152",
                       "https://127.0.0.1:49152", "https://example.invalid", "null",
                       url + ".example.invalid", url + "/path"):
            assert c.get(route, headers={**headers, "Origin": origin}).status_code == 403, origin
        assert c.get(route, headers={**headers, "Origin": "http://localhost:5173"}).status_code == 200
        assert c.get(route, headers=headers).status_code == 200
        assert c.get(route, headers={**headers, "Origin": url, "Host": "example.invalid"}).status_code == 403
    with TestClient(app, base_url=url, client=("203.0.113.5", 50000)) as c:
        assert c.get(route, headers={**headers, "Origin": url}).status_code == 403

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    origin = f"http://127.0.0.1:{sock.getsockname()[1]}"
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page()
                # Real browser sends Origin automatically for the DELETE.
                page.goto(origin + "/docs", wait_until="domcontentloaded")
                result = page.evaluate("""async ({sid}) => {
                  const r = await fetch('/api/conexiones/api-key/openai', {
                    method: 'DELETE', headers: {'X-Sesion': sid}
                  });
                  return {status: r.status, ok: r.ok};
                }""", {"sid": sid})
                assert result == {"status": 200, "ok": True}, result
            finally:
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        sock.close()
    print("PASS: exact dynamic desktop origin, real Chromium mutation, other origins and remote peer rejected.")
