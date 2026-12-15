"""Native source navigation: evidence, not a compiler or proof of closure."""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import trasplante as t

def run():
    files={
      "src/main.cpp":'#include "../include/math.hpp"\n#include <vector>\n#include "dup.h"\nint main(){return value();}\n',
      "include/math.hpp":"#pragma once\nint value(){return 42;}\n",
      "a/dup.h":"#pragma once\n",
      "b/dup.h":"#pragma once\n",
      "src/main/java/demo/App.java":"package demo;\nimport tools.Value;\nimport static tools.Value.get;\nimport java.util.List;\nimport other.*;\nclass App {}\n",
      "src/main/java/tools/Value.java":"package tools;\nclass Value { static int get(){return 42;} }\n",
      "src/unknown.xyz":"text in a new technology\n",
    }
    with tempfile.TemporaryDirectory(prefix="openmeld-trace-native-") as td:
        root=Path(td)
        for name,text in files.items():
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding="utf8")
        cpp=t.analizar(root,["src/main.cpp"])
        paths={x["ruta"] for x in cpp["archivos"]}
        assert "include/math.hpp" in paths and not {"a/dup.h","b/dup.h"}&paths
        assert any(x["referencia"]=="include_ambiguo:dup.h" for x in cpp["sin_resolver"])
        assert any(x["referencia"]=="include_externo_o_sistema:vector" for x in cpp["sin_resolver"])
        assert t.resumen(cpp)["estado"]=="parcial"
        java=t.analizar(root,["src/main/java/demo/App.java"])
        assert "src/main/java/tools/Value.java" in {x["ruta"] for x in java["archivos"]}
        assert any(x["referencia"]=="java_import_comodin:other.*" for x in java["sin_resolver"])
        assert t.resumen(java)["estado"]=="parcial"
        other=t.analizar(root,["src/unknown.xyz"])
        assert other["sin_resolver"] and t.resumen(other)["estado"]=="parcial"
        assert t.inventario(root)=={name:__import__("hashlib").sha256((root/name).read_bytes()).hexdigest() for name in files}
    print("PASS C/C++ and Java navigation: local imports, ambiguity, unresolved native tooling and unknown-language fallback",flush=True)
if __name__=="__main__":run()
