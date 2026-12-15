"""Read-only JAR license evidence, plus optional real Maven Central acquisition.
The real check uses the existing Docker registry relay, not a Java build;
it cannot certify a compiler or a Java application.
"""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_neutralidad_go_docker import LICENSE

PURL="pkg:maven/org.apache.commons/commons-lang3@3.20.0"
META="META-INF/maven/org.apache.commons/commons-lang3/pom.properties"
NOTICE="META-INF/LICENSE.txt"
POM="""<project xmlns="http://maven.apache.org/POM/4.0.0">
<modelVersion>4.0.0</modelVersion><groupId>local.fixture</groupId>
<artifactId>license-probe</artifactId><version>1.0</version>
<dependencies><dependency><groupId>org.apache.commons</groupId>
<artifactId>commons-lang3</artifactId><version>3.20.0</version>
</dependency></dependencies></project>
"""
PROPS="groupId=org.apache.commons\nartifactId=commons-lang3\nversion=3.20.0\n"

def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("invalid archive evidence accepted")

def unit(root):
    from app import runtime_archive_evidence as a, runtime_deps as dep
    p=root/"unit.jar"
    with ZipFile(p,"w") as z:
        z.writestr(META,PROPS);z.writestr(NOTICE,LICENSE)
    assert a.leer(root,"unit.jar",NOTICE,PURL)==LICENSE.encode()
    assert a.leer(root,"unit.jar",NOTICE,PURL+"?type=jar")==LICENSE.encode()
    reject(lambda:a.leer(root,"unit.jar",NOTICE,PURL.replace("3.20.0","3.19.0")))
    reject(lambda:a.leer(root,"unit.jar","../LICENSE.txt",PURL))
    reject(lambda:a.leer(root,"unit.jar","META-INF/MISSING",PURL))
    with ZipFile(p,"a") as z:z.writestr("META-INF/maven/other/x/pom.properties","groupId=other")
    reject(lambda:a.leer(root,"unit.jar",NOTICE,PURL))
    assert "miembro" not in dep.Aviso(purl=PURL,ruta="LICENSE",licencia="Apache-2.0").model_dump()
    assert dep.Aviso(purl=PURL+"?type=jar",ruta="artifact.jar",miembro=NOTICE,licencia="Apache-2.0").miembro==NOTICE
    print("PASS JAR exact PURL, member, ambiguity and traversal checks",flush=True)

async def real(root,dynamic=False):
    from app import runtime_deps as dep, runtime_docker as d, workspace
    from app.validacion import fuentes_docker
    source=root/"source";source.mkdir()
    (source/"pom.xml").write_text(POM,encoding="utf8")
    (source/"LICENSE").write_text(LICENSE,encoding="utf8")
    (source/"main.py").write_text("print('archive fixture')\n",encoding="utf8")
    workspace.inicializar()
    report,ids=await fuentes_docker.inventario(source,root)
    print("Actual source scanner identities:",ids,flush=True)
    assert report["estado"]=="ok" and len(ids)==1 and ids[0] in (PURL,PURL+"?type=jar"),(report,ids)
    url="https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.20.0/commons-lang3-3.20.0.jar"
    # Transport fixture only: the publisher's SHA-512 and SHA-256 sidecars
    # returned 404 in jobs 28-30. Resolve a SHA-256 from the first TLS registry
    # retrieval, then require that exact lock on a second retrieval. This is
    # a generated lock, NOT a publisher signature or checksum. No Java code
    # from this archive is executed.
    resolve="""from pathlib import Path
import hashlib,urllib.request
data=urllib.request.urlopen(%r,timeout=40).read(5000000)
assert 0<len(data)<5000000
Path('artifact.sha256').write_text(hashlib.sha256(data).hexdigest()+'\\n')
"""%url
    download="""from pathlib import Path
import hashlib,urllib.request
u=%r
try:
    data=urllib.request.urlopen(u,timeout=40).read(5000000)
    assert 0<len(data)<5000000
    expected=Path('artifact.sha256').read_text().strip()
    assert hashlib.sha256(data).hexdigest()==expected
    Path('/openmeld-deps/commons-lang3-3.20.0.jar').write_bytes(data)
except Exception as exc:
    print(type(exc).__name__,str(exc)[:180],flush=True)
    raise
"""%url
    c={"modo":"comando","servicios":[{"nombre":"cli","imagen":"python:3.12-alpine","comando":["python","main.py"]}],"entrada":"cli",
       "aprovisionamiento":[{"servicio":"cli","declaraciones":["pom.xml","artifact.sha256"],"registros":["repo.maven.apache.org"],
       "resolver":["python","-c",resolve],"comando":["python","-c",download],"verificar":["python","-c","import zipfile;assert zipfile.is_zipfile('/openmeld-deps/commons-lang3-3.20.0.jar')"],
       "avisos":[{"purl":ids[0],"ruta":"commons-lang3-3.20.0.jar","miembro":NOTICE,"licencia":"Apache-2.0"}]}]}
    lockname="artifact.sha256"
    permits={lockname}
    if dynamic:
        lockname="artifacts.lock.json"
        jarname="commons-lang3-3.20.0.jar"
        resolve=resolve.replace("import hashlib,urllib.request","import hashlib,urllib.request,json")
        resolve=resolve[:resolve.index("Path('artifact.sha256')")]+(
            "Path('artifacts.lock.json').write_text(json.dumps({%r:{'purl':%r,'sha256':hashlib.sha256(data).hexdigest()}}))\n"%(jarname,ids[0]))
        # Simulate discovering a dependency during resolution after sealing
        # a policy with no package identity. This is a transport fixture,
        # not the Maven CLI or paid inference.
        resolve+="Path('pom.xml').write_text(%r)\n"%POM
        (source/"pom.xml").write_text(POM[:POM.index("<dependencies>")]+"</project>\n",encoding="utf8")
        download=download.replace("import hashlib,urllib.request","import hashlib,urllib.request,json").replace(
            "Path('artifact.sha256').read_text().strip()","json.loads(Path('artifacts.lock.json').read_text())[%r]['sha256']"%jarname)
        p=c["aprovisionamiento"][0]
        p.update(declaraciones=["pom.xml",lockname],resolver=["python","-c",resolve],comando=["python","-c",download],
                 avisos=[],licencias_dinamicas=["Apache-2.0"],lock_artefactos=lockname)
        permits={lockname,"pom.xml"}
    runtime=await asyncio.to_thread(d.planificar,c)
    import re
    changes=await dep.resolver(runtime,source,"cli",permits)
    assert set(changes)==permits,changes
    if dynamic:
        lock=json.loads(changes[lockname])
        lock_sha=lock[jarname]["sha256"]
        assert changes["pom.xml"]==POM and lock[jarname]["purl"]==ids[0]
        assert not (source/lockname).exists() and "<dependencies>" not in (source/"pom.xml").read_text()
    else:
        lock_sha=changes[lockname].strip()
    assert re.fullmatch(r"[a-f0-9]{64}",lock_sha)
    for name,value in changes.items():(source/name).write_text(value,encoding="utf8",newline="")
    print("Actual TLS registry resolution generated SHA-256 lock; publisher checksum unavailable.",flush=True)
    record=None
    try:
        from unittest.mock import patch
        original=dep._docker
        def observe(*args,**kwargs):
            if args and args[-1]==download:
                r=original(*args,**kwargs,capturar=True)
                if r["codigo"]!=0:
                    print("Registry acquisition failed:",r["salida"],flush=True)
                    raise RuntimeError("Registry acquisition did not complete.")
                return r["salida"]
            return original(*args,**kwargs)
        scan_original=fuentes_docker.inventario
        async def scan_observe(*args,**kwargs):
            report,ids=await scan_original(*args,**kwargs)
            if Path(args[0]).name=="scan-cache":
                print("Actual cache scanner identities:",ids,report,flush=True)
            return report,ids
        with patch.object(dep,"_docker",side_effect=observe),patch.object(fuentes_docker,"inventario",side_effect=scan_observe):
            record=(await dep.preparar(runtime,source))["cli"]
        assert record["purls"]==ids and record["avisos"][0]["miembro"]==NOTICE
        if dynamic:
            from app import runtime_dependency_evidence as de
            # Audit an exact snapshot with independent scanner IDs, then
            # prove invalid locks, missing scanner evidence and extra files
            # cannot be accepted as dynamic archive evidence.
            snapshot=root/"dynamic-snapshot"
            await asyncio.to_thread(dep._snapshot,runtime,record,snapshot)
            lock=de.leer_lock(source/lockname,set(ids))
            assert de.descubrir(snapshot,set(ids),lock=lock,instalados=ids)[0]["miembro"]==NOTICE
            reject(lambda:de.descubrir(snapshot,set(ids),lock=lock,instalados=[]))
            altered={jarname:{**lock[jarname],"sha256":"0"*64}}
            reject(lambda:de.descubrir(snapshot,set(ids),lock=altered,instalados=ids))
            (snapshot/"extra.txt").write_text("unowned")
            reject(lambda:de.descubrir(snapshot,set(ids),lock=lock,instalados=ids))
            (snapshot/"extra.txt").unlink()
            print("PASS dynamic JAR identity and lock after seal; altered lock, extra file, missing scanner evidence rejected",flush=True)
        data={"scope":"real_dynamic_maven_archive_no_java_execution" if dynamic else "real_maven_archive_notice_no_java_execution","no_paid_ai":True,"purls":record["purls"],
              "archive_inventory":record["inventario"],"dynamic_policy":dynamic,"lock_sha256":lock_sha,"lock_source":"first TLS registry retrieval; second download matched; no publisher checksum/signature","avisos":[{k:v for k,v in a.items() if k!="texto"} for a in record["avisos"]]}
        import secrets
        path=Path("qa/reports")/("qa-jar-license-"+secrets.token_hex(8)+".json")
        path.write_text(json.dumps(data,indent=2),encoding="utf8")
        print("PASS real JAR source/cache identity, license, antivirus, Trivy and OSV",path,flush=True)
    finally:
        if record:await asyncio.to_thread(dep._remove,"volume",record["volumen"])

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-jar-evidence-") as td:
        root=Path(td)
        os.environ.update(OPENFORGE_DATA=str(root/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",
           OPENFORGE_SESIONES=str(root/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        unit(root)
        if "--real" in sys.argv:asyncio.run(real(root,dynamic="--dynamic" in sys.argv))
