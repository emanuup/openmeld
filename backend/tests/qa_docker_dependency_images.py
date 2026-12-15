"""Targeted scanner diagnostic: only vulnerability IDs, versions and counts."""
import json
import subprocess
import sys
for image in sys.argv[1:]:
    p=subprocess.run(["trivy","image","--config","","--ignorefile","","--secret-config","","--scanners","vuln,secret","--format","json","--quiet","--skip-version-check","--timeout","3m",image],capture_output=True,encoding="utf8",errors="replace",timeout=210)
    if p.returncode:
        print(image,"scanner failed",p.returncode,flush=True);continue
    data=json.loads(p.stdout)
    print(image,flush=True)
    for row in data.get("Results",[]):
        high=[{k:x.get(k) for k in ("VulnerabilityID","PkgName","InstalledVersion","FixedVersion","Severity")} for x in row.get("Vulnerabilities",[]) if x.get("Severity") in ("HIGH","CRITICAL")]
        if high or row.get("Secrets"):print(json.dumps({"target":row.get("Target","")[:180],"high_critical":high,"secret_count":len(row.get("Secrets",[]))}),flush=True)
    print("SCAN_COMPLETE",flush=True)
