"""Controlled scope/contract regression; not a real-provider or Docker delivery claim."""
import sys
import asyncio
import hashlib
import json
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_ensamblaje_v4 import setup, FILES
from app.agentes import constructor_universal as u, planificador
from app import orquestacion_v3 as v3


async def exercise_mini():
    class Connected:
        calls=0
        async def proponer(self, contexto):
            self.calls+=1
            assert contexto["criterio"]=="fixture"
            return u.Turno(decision="sin_cambios",motivo="fixture")
    connected=Connected()
    observed=[]
    async def apply(turno):
        observed.append(turno.decision)
        return None,{"decision":"solicitar_cambios","evidencia":"fixture build error"},"signature"
    result=await u.ejecutar_mini(connected,{"criterio":"fixture"},apply)
    assert connected.calls==1 and observed==["sin_cambios"] and result[1]["evidencia"]=="fixture build error"
    result=await u.ejecutar_mini(connected,{"criterio":"fixture"},apply,u.Turno(decision="sin_cambios",motivo="saved"))
    assert connected.calls==1 and len(observed)==2
    async def pause(turno):return None,None,None
    assert await u.ejecutar_mini(connected,{"criterio":"fixture"},pause)==(None,None,None)
    print("PASS upstream agent run, actual environment dispatch, observation, saved proposal and pause")


def test_planning_transport():
    from app.ia.proveedores.codex_local import extraer_final
    from pydantic import ValidationError
    refs={"Pbase":{"repo":"owner/base","editable":True},"Pdonor":{"repo":"owner/donor","editable":True},"Pmanifest":{"repo":"owner/base","editable":False}}
    schema=planificador.schema_workspace(refs,"owner/base",["Criterion"],["owner/base","owner/donor"])
    proposal={"accion":"definir","cobertura":{"requisito":"Criterion","repos":["owner/base","owner/donor"],"enfoque":"Integrate","nuevos":["src/x.js"],"subtareas":[{"enfoque":"Integrate","referencias":["Pbase"]}],"referencias_reuso":["Pbase","Pdonor"]}}
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"final.json"
        path.write_text(json.dumps(proposal),encoding="utf8")
        assert extraer_final(path,schema)[0].cobertura.subtareas[0].referencias==["Pbase"]
        for invalid in (["Pdonor"],["Pmanifest"],["Punknown"],[]):
            proposal["cobertura"]["subtareas"][0]["referencias"]=invalid
            path.write_text(json.dumps(proposal),encoding="utf8")
            try:extraer_final(path,schema)
            except ValidationError:pass
            else:raise AssertionError("Invalid editing authority")
    print("PASS native final response and dynamically constrained editing references")


def run():
    test_planning_transport()
    original={"src/a.js":"export const a=1;\n"}
    plan={"componentes":[{"repo":"fixture/base","estrategia":"base","commit":"abc","sha256":"def","licencia":"MIT"}]}
    view=u.vista_revision_workspace(original,original,plan,u.Turno(decision="sin_cambios",motivo="Reusar base"))
    assert view["delta_verificado"]=={"sin_cambios":["src/a.js"],"modificados":[],"nuevos":[],"modo":"sin_cambios"}
    assert view["cambios_originales"]=={"src/a.js":[]} and view["fuentes_base"][0]["repo"]=="fixture/base"
    print("PASS exact unchanged-base review evidence")
    vendor=Path(u.__file__).parent/"vendor/minisweagent"
    manifest=json.loads((vendor/"UPSTREAM.json").read_text(encoding="utf-8"))
    for name,info in manifest["files"].items():
        assert hashlib.sha256((vendor/name).read_bytes()).hexdigest()==info["sha256_vendored"]
    assert hashlib.sha256((vendor/"LICENSE.md").read_bytes()).hexdigest()==manifest["license_sha256"]
    asyncio.run(exercise_mini())
    with tempfile.TemporaryDirectory() as tmp:
        h, antes, data, roots = setup(Path(tmp))
        catalogs = {c["repo"]: (c, roots[c["repo"]], planificador._catalogo_archivos(roots[c["repo"]]))
                    for c, _ in data[1:]}
        refs = u.contexto_donantes(h, antes, catalogs)
        ops = [{"archivo": v["ruta"], "operacion": "copiar", "referencia_copia": k,
                "referencias_fuente": [k], "motivo": "Copiar fuente exacta"} for k, v in refs.items()]
        after, attributions = u.materializar(h, antes, refs, u.Turno(decision="aplicar", motivo="Integrar", archivos=ops))
        assert len(attributions) == 3 and all(a["modo"] == "copia_exacta" for a in attributions)
        assert after["src/total.js"] == FILES[1]["src/total.js"]
        assert not (roots["fixture/base"] / "src/total.js").exists()
        for invalid in ("../../escape.js", "package.json", "src/not-approved.js"):
            try:
                u.materializar(h, antes, refs, u.Turno(decision="aplicar", motivo="Invalid",
                    archivos=[{"archivo": invalid, "operacion": "escribir", "contenido": "x", "motivo": "Invalid"}]))
            except ValueError:
                pass
            else:
                raise AssertionError("Scope escaped: " + invalid)
        assert not u.habilitado({"trasplante_version": "1", "propuesta": {}})
        assert u.habilitado({"trasplante_version": "1", "propuesta": {"constructor_workspace": u.VERSION}})
        base = {"constructor": "Vite", "evidencia": {"host_vite": True}}
        assert v3.elegible_workspace([base, {"estrategia": "fuente", "evidencia": {}}], None)
        assert not v3.elegible_workspace([base, {"estrategia": "montaje"}], None)
        assert not v3.elegible_workspace([base], {"perfil": "docker-general-v1"})
        assert planificador.DecisionWorkspace.model_json_schema()["properties"]["infraestructura"]["type"] == "null"
    print("PASS scoped exact copies, protected paths, sealed mode and static eligibility")


if __name__ == "__main__":
    run()
