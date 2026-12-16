"""Real public GitHub read-only tool experiment, no model or repo execution."""
import asyncio,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"backend"))
from app.herramientas import github_investigacion as gh
sample=json.loads((ROOT/"qa/reports/stage2-complete-real.json").read_text(encoding="utf-8"))["independent_read"]
repo,sha,path=sample["repo"],sample["commit"],sample["path"]
ranges=[(21,34),(35,48),(71,84)]

async def main():
    # Fresh clients for three independent reads, versus one scoped cache.
    t=time.monotonic()
    baseline=[await gh.leer(repo,sha,path,a,b) for a,b in ranges]
    s1=round(time.monotonic()-t,3)
    assert all("error" not in x for x in baseline)
    async with gh.recursos() as scope:
        t=time.monotonic()
        optimized=[await gh.leer(repo,sha,path,a,b) for a,b in ranges]
        s2=round(time.monotonic()-t,3)
        assert baseline==optimized and scope.peticiones==1 and scope.aciertos==2
        tree=await gh.mapa(repo,sha,consulta="app tasks",cantidad=100)
        assert "error" not in tree and any(x["ruta"]==path for x in tree["entradas"])
        symbols=await gh.mapa(repo,sha,path,"localStorage filter edit",cantidad=50)
        assert symbols["motor"]=="tree-sitter" and symbols["simbolos"]
        fragment=await gh.localizar(repo,sha,path,"localStorage",cantidad=18)
        assert "error" not in fragment and any("localStorage" in l["texto"] for l in fragment["lineas"])
        # Same source slice: verify after all new tools, without cache.
        counts={"http":scope.peticiones,"cache_hits":scope.aciertos,"tree_entries":tree["total_mapa"],
                "symbol_entries":symbols["total_mapa"],"motor":symbols["motor"]}
    read=await gh.leer(repo,sha,path,fragment["desde"],fragment["hasta"])
    assert read["lineas"]==fragment["lineas"]
    r={"mode":"real_github_no_ai","repo":repo,"commit":sha,"path":path,
       "identical_three_reads":True,"separate":{"http":3,"seconds":s1},
       "pooled":{"http":1,"seconds":s2},"additional_tools":counts,
       "exact_independent_fragment":True,"range":[fragment["desde"],fragment["hasta"]]}
    (ROOT/"qa/reports/v3-tools-real.json").write_text(json.dumps(r,indent=2),encoding="utf-8")
    print(json.dumps(r))
if __name__=="__main__":asyncio.run(main())
