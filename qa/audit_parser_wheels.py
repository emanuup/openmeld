"""Fetch only pinned official PyPI wheels, verify hash/license/metadata and OSV.
No wheel content is imported by this audit; no project source is executed.
"""
import hashlib,json,sys,urllib.request,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/".openmeld"/"qa-v3"/"wheels"
DIR.mkdir(parents=True,exist_ok=True)
PACKAGES={
"tree-sitter":("0.25.2","tree_sitter-0.25.2-cp311-cp311-win_amd64.whl","56ac6602c7d09c2c507c55e58dc7026b8988e0475bd0002f8a386cce5e8e8adc"),
"tree-sitter-python":("0.25.0","tree_sitter_python-0.25.0-cp310-abi3-win_amd64.whl","9bcde33f18792de54ee579b00e1b4fe186b7926825444766f849bf7181793a76"),
"tree-sitter-javascript":("0.25.0","tree_sitter_javascript-0.25.0-cp310-abi3-win_amd64.whl","e5ed840f5bd4a3f0272e441d19429b26eedc257abe5574c8546da6b556865e3c"),
"tree-sitter-typescript":("0.23.2","tree_sitter_typescript-0.23.2-cp39-abi3-win_amd64.whl","3f730b66396bc3e11811e4465c41ee45d9e9edd6de355a58bbbc49fa770da8f9")
}
def get(url):
    with urllib.request.urlopen(url,timeout=12) as r:return r.read(20_000_001)
query={"queries":[{"package":{"name":n,"ecosystem":"PyPI"},"version":v[0]} for n,v in PACKAGES.items()]}
req=urllib.request.Request("https://api.osv.dev/v1/querybatch",json.dumps(query).encode(),{"Content-Type":"application/json"})
with urllib.request.urlopen(req,timeout=15) as r:osv=json.load(r)["results"]
assert len(osv)==len(PACKAGES) and not any(r.get("vulns") for r in osv)
rows=[]
for n,(v,filename,expected) in PACKAGES.items():
    meta=json.loads(get("https://pypi.org/pypi/"+n+"/"+v+"/json"))
    f=next(x for x in meta["urls"] if x["filename"]==filename)
    assert f["digests"]["sha256"]==expected and f["url"].startswith("https://files.pythonhosted.org/")
    raw=get(f["url"]);assert len(raw)<20_000_001 and hashlib.sha256(raw).hexdigest()==expected
    p=DIR/filename;p.write_bytes(raw)
    with zipfile.ZipFile(p) as z:
        files=z.namelist()
        assert all(not x.startswith(("/","\\")) and ".." not in x.split("/") and "\\" not in x and not x.lower().endswith(".pth") and ".data/scripts/" not in x for x in files)
        licenses=[x for x in files if "license" in x.lower() and ".dist-info/" in x.lower()]
        assert any(b"Permission is hereby granted" in z.read(x) for x in licenses)
        metadata=z.read(next(x for x in files if x.endswith(".dist-info/METADATA"))).decode("utf-8")
        assert "Version: "+v+"\n" in metadata.replace("\r\n","\n")
        deps=[x for x in metadata.splitlines() if x.startswith("Requires-Dist:")]
        assert all("extra ==" in x for x in deps)
    rows.append({"name":n,"version":v,"wheel":filename,"sha256":expected,"license":"MIT","osv_ids":[],"non_optional_dependencies":0})
    print("VERIFIED",n,v,flush=True)
report={"method":"official PyPI wheel SHA256 + archive metadata/license + OSV querybatch; not a full binary audit","packages":rows}
(ROOT/"qa/reports/v3-parser-dependencies.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
