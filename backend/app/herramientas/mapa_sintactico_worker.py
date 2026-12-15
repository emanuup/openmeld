"""Static navigation only. Executed in an isolated Python process with stdin data.
No imports or execution of the repository being inspected. No file paths from
the remote repository are opened. Parser crashes/timeouts do not stop research.
"""
import ast
import json
import re
import sys

MAX_BYTES=256*1024
NAME=re.compile(r"[A-Za-z_$][A-Za-z0-9_$]{0,119}\Z")
KINDS={"function_declaration","generator_function_declaration","function_definition",
       "class_declaration","class_definition","method_definition","method_signature",
       "interface_declaration","type_alias_declaration","enum_declaration","abstract_class_declaration"}
FUNCTIONS={"arrow_function","function_expression","generator_function","function"}

def _name(raw,node):
    if node is None:return None
    try:name=raw[node.start_byte:node.end_byte].decode("utf-8")
    except UnicodeError:return None
    return name if NAME.fullmatch(name) else None

def _lexical(lines,query):
    words=set(re.findall(r"[a-z0-9_]{2,60}",query.casefold())[:24])
    if not words:return []
    hits=[]
    for n,line in enumerate(lines,1):
        if not line:continue
        parts=set(re.findall(r"[a-z0-9_]+",re.sub(r"([a-z0-9])([A-Z])",r"\1 \2",line).casefold()))
        common=words & parts
        if common:hits.append({"nombre":" ".join(sorted(common)),"tipo":"coincidencia_textual","desde":n,"hasta":n})
    return hits

def analizar(texto,extension,consulta):
    raw=texto.encode("utf-8")
    if len(raw)>MAX_BYTES:return {"motor":"no_disponible","simbolos":[],"nota":"Archivo grande: usa leer por rangos."}
    rows=[]
    motor="lexico"
    try:
        from tree_sitter import Language, Parser
        if extension==".py":
            import tree_sitter_python as grammar
            lang=grammar.language()
        elif extension in (".js",".jsx",".mjs",".cjs"):
            import tree_sitter_javascript as grammar
            lang=grammar.language()
        elif extension in (".ts",".tsx",".mts",".cts"):
            import tree_sitter_typescript as grammar
            lang=grammar.language_tsx() if extension==".tsx" else grammar.language_typescript()
        else:lang=None
        if lang is not None:
            parser=Parser(Language(lang))
            # External worker also has a wall-clock timeout.
            tree=parser.parse(raw)
            if tree is not None:
                motor="tree-sitter"
                stack=[tree.root_node]
                while stack:
                    node=stack.pop()
                    name=None
                    if node.type in KINDS:name=_name(raw,node.child_by_field_name("name"))
                    elif node.type=="variable_declarator":
                        value=node.child_by_field_name("value")
                        if value is not None and value.type in FUNCTIONS:
                            name=_name(raw,node.child_by_field_name("name"))
                    if name:
                        rows.append({"nombre":name,"tipo":node.type,"desde":node.start_point.row+1,
                                     "hasta":node.end_point.row+(1 if node.end_point.column else 0)})
                    stack.extend(reversed(node.named_children))
    except (ImportError,ValueError,TypeError,RuntimeError,AttributeError):
        rows=[]
        motor="lexico"
    if motor=="lexico" and extension==".py":
        try:
            tree=ast.parse(texto)
            motor="ast"
            for node in ast.walk(tree):
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and NAME.fullmatch(node.name):
                    rows.append({"nombre":node.name,"tipo":type(node).__name__,"desde":node.lineno,"hasta":node.end_lineno or node.lineno})
        except (SyntaxError,ValueError,RecursionError):pass
    # Navigation results are not evidence. Even a syntactic definition is
    # not proof of implementation. Return line coordinates only, no snippets.
    rows.extend(_lexical(texto.splitlines(),consulta))
    terms=set(re.findall(r"[a-z0-9_]{2,60}",consulta.casefold())[:24])
    def score(r):
        n=re.sub(r"([a-z0-9])([A-Z])",r"\1 \2",r["nombre"]).casefold()
        return (sum(t in n for t in terms),r["tipo"]!="coincidencia_textual",-r["desde"])
    rows.sort(key=score,reverse=True)
    return {"motor":motor,"simbolos":rows,"nota":"Mapa estatico de navegacion; usa leer para evidencia exacta."}

if __name__=="__main__":
    try:
        d=json.loads(sys.stdin.buffer.read(MAX_BYTES*4+8192))
        if not isinstance(d["texto"],str) or not isinstance(d["extension"],str) or not isinstance(d["consulta"],str):raise ValueError()
        out=analizar(d["texto"],d["extension"],d["consulta"])
        print(json.dumps(out,ensure_ascii=True,separators=(",",":")))
    except (ValueError,KeyError,TypeError):
        print('{"motor":"no_disponible","simbolos":[],"nota":"Entrada no analizable; usa leer."}')
