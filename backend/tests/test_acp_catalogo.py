"""ACP model selectors are structured and provider-specific."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia.proveedores.acp_catalogo import normalizar

datos={"models":{"currentModelId":"base-high","availableModels":[{"modelId":"base-high","name":"Base high"},{"modelId":"base-low","name":"Base low"}]},
       "configOptions":[{"id":"model","category":"model","type":"select","currentValue":"base","options":[{"value":"base","name":"Base"}]}]}
assert normalizar(datos)==[{"id":"base","nombre":"Base","isConfigured":True}]
assert [r["id"] for r in normalizar(datos,preferir_variantes_legacy=True)]==["base-high","base-low"]
assert normalizar(datos,preferir_variantes_legacy=True)[0]["isConfigured"] is True
grouped={"configOptions":[{"category":"model","type":"select","currentValue":"b","options":[{"groupId":"g","name":"Group","options":[{"value":"a","name":"A"},{"value":"b","name":"B"}]}]}]}
assert normalizar(grouped)[1]["isConfigured"]
assert normalizar({}) is None
for malformed in (None, {"models":{"availableModels":[{"modelId":"-invalid"}]}}, {"models":{"availableModels":[{"modelId":"a"},{"modelId":"a"}]}}, {"configOptions":[{"category":"model","type":"select"},{"category":"model","type":"select"}]}):
    try: normalizar(malformed)
    except ValueError: pass
    else: raise AssertionError("Malformed or ambiguous ACP catalogue accepted")
print("ACP v1 configuration/legacy variants, exact defaults, groups, duplicate and ambiguous data rejection OK")
