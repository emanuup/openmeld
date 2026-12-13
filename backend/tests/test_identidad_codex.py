"""Only allowlisted account metadata may leave the official RPC adapter."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ia.proveedores.identidad_codex import resumir
cuenta={"email":"test@example.com","planType":"pro","type":"chatgpt","accessToken":"fake-secret"}
sesiones={"sessions":[{"isActive":True,"email":"test@example.com","selectedWorkspaceAccountId":"b","workspaces":[{"accountId":"a","name":"Other"},{"accountId":"b","name":"Team"}]}]}
assert resumir(cuenta,sesiones)=={"correo":"test@example.com","workspace":"Team","plan":"pro","tipo":"chatgpt"}
assert resumir(cuenta,{"sessions":[{"isActive":True,"email":"other@example.com","selectedWorkspaceAccountId":"b","workspaces":[{"accountId":"b","name":"Wrong"}]}]})["workspace"] is None
assert resumir(cuenta)["workspace"] is None
assert resumir(None)=={"correo":None,"workspace":None,"plan":None,"tipo":None}
print("Identity allowlist and selected-workspace matching OK")
