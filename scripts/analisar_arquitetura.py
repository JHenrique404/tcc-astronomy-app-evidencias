"""Inventario estatico do recorte, sem inferir acoplamento dinamico completo."""
import ast
import json
from pathlib import Path
import sys


def analyze(root):
    paths = sorted((root / "core").glob("*.py")) + [
        root / "utils/conversions.py", root / "services/nasa_api.py"]
    paths = [p for p in paths if p.name != "__init__.py"]
    modules = {}
    for path in paths:
        name = path.relative_to(root).as_posix().removesuffix(".py").replace("/", ".")
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module)
        definitions = [{"name": node.name, "line": node.lineno,
                        "end_line": node.end_lineno}
                       for node in tree.body
                       if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
        modules[name] = {"path": path.relative_to(root).as_posix(),
                         "imports": sorted(imports), "definitions": definitions}
    edges = [{"from": name, "to": dependency}
             for name, info in modules.items()
             for dependency in info["imports"] if dependency in modules]
    no_infrastructure = []
    forbidden = {"requests", "services", "socket", "urllib", "http", "subprocess"}
    for name, info in modules.items():
        if name.startswith(("core.", "utils.")):
            if not {x.split(".")[0] for x in info["imports"]} & forbidden:
                no_infrastructure.append(name)
    return {"method": "AST: imports declarados em sete modulos, excluindo __init__.py",
            "modules": modules, "internal_edges": edges,
            "domain_modules_without_infrastructure_imports": no_infrastructure,
            "limitation": "Nao mede imports dinamicos, chamadas transitivas ou coesao semantica"}


if __name__ == "__main__":
    result = analyze(Path(sys.argv[1]).resolve())
    assert len(result["modules"]) == 7
    assert len(result["internal_edges"]) == 2
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"modules": len(result["modules"]),
                      "internal_edges": result["internal_edges"],
                      "domain_without_infrastructure": len(
                          result["domain_modules_without_infrastructure_imports"])}))
