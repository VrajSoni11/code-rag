"""Phase 1: split a repo into functions, classes and blocks of code."""
import ast
import json
import sys
import warnings
from pathlib import Path

import tree_sitter_javascript as js
import tree_sitter_typescript as ts
from tree_sitter import Language, Parser

SKIP = {".git", ".venv", "venv", "env", "__pycache__", "node_modules", "build", "dist", "site-packages",
        ".next", "out", "coverage", "target", "vendor", "bin", "obj"}
# Parsed by structure
GRAMMARS = {".js": js.language, ".jsx": js.language, ".mjs": js.language, ".cjs": js.language,
            ".ts": ts.language_typescript, ".tsx": ts.language_tsx}
# Split into overlapping blocks of lines
TEXT = {".html", ".css", ".scss", ".vue", ".svelte", ".java", ".kt", ".go", ".rs", ".c", ".h",
        ".cpp", ".hpp", ".cs", ".php", ".rb", ".swift", ".dart", ".sql", ".sh"}
WINDOW, OVERLAP = 80, 10
DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def first_line(node) -> int:
    """Include decorators such as @app.route in the chunk."""
    return min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])


def make_chunk(path, lines, name, kind, start, end) -> dict:
    return {"file": path, "name": name, "kind": kind, "start": start, "end": end,
            "code": "\n".join(lines[start - 1:end])}


def walk(path, lines, body, prefix=""):
    for node in body:
        if not isinstance(node, DEFS):
            continue
        name, start = prefix + node.name, first_line(node)
        if isinstance(node, ast.ClassDef):
            # Class header only; methods and nested classes get their own chunks
            inner = [first_line(n) for n in node.body if isinstance(n, DEFS)]
            end = max(start, min(inner) - 1) if inner else node.end_lineno
            yield make_chunk(path, lines, name, "class", start, end)
            yield from walk(path, lines, node.body, name + ".")
        else:
            yield make_chunk(path, lines, name, "function", start, node.end_lineno)


def windows(path, lines, name, kind, start, end):
    """Keep short ranges whole; cut long ones into overlapping blocks."""
    while True:
        stop = min(start + WINDOW - 1, end)
        chunk = make_chunk(path, lines, name, kind, start, stop)
        if chunk["code"].strip():
            yield chunk
        if stop == end:
            return
        start = stop - OVERLAP + 1


def js_name(node, source):
    """Name of a top-level function, class, component, type or route."""
    if node.type == "export_statement":
        inner = node.child_by_field_name("declaration") or node.child_by_field_name("value")
        return (js_name(inner, source) or "default export") if inner else None
    if node.type in ("lexical_declaration", "variable_declaration"):
        for child in node.named_children:
            value = child.child_by_field_name("value")
            if value and value.type in ("arrow_function", "function_expression", "call_expression"):
                return child.child_by_field_name("name").text.decode()
        return None
    if node.type == "expression_statement":  # e.g. app.get("/users", ...)
        many = node.end_point[0] > node.start_point[0]
        return source.split("\n")[node.start_point[0]].strip()[:60] if many else None
    name = node.child_by_field_name("name")
    return name.text.decode() if name else None


def chunk_js(path, source, lines, grammar):
    tree = Parser(Language(grammar())).parse(source.encode())
    loose = None  # run of imports, constants and other short statements
    for node in tree.root_node.children:
        start, end = node.start_point[0] + 1, node.end_point[0] + 1
        name = js_name(node, source)
        if name is None:
            loose = (loose[0] if loose else start, end)
            continue
        if loose:
            yield from windows(path, lines, "<module>", "module", *loose)
            loose = None
        yield from windows(path, lines, name, "block", start, end)
    if loose:
        yield from windows(path, lines, "<module>", "module", *loose)


def chunk_file(file: Path, root: Path) -> list[dict]:
    source = file.read_text(encoding="utf-8-sig")  # also normalises line endings
    lines = source.split("\n")
    path = file.relative_to(root).as_posix()
    suffix = file.suffix.lower()
    if suffix in GRAMMARS:
        return list(chunk_js(path, source, lines, GRAMMARS[suffix]))
    if suffix != ".py":
        # Very long lines usually mean minified or generated files
        if any(len(line) > 2000 for line in lines):
            return []
        return list(windows(path, lines, file.name, "block", 1, len(lines)))

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        tree = ast.parse(source)
    chunks = list(walk(path, lines, tree.body))

    # Imports, constants and other top-level code
    top = [n for n in tree.body if not isinstance(n, DEFS)]
    if top:
        code = "\n".join("\n".join(lines[n.lineno - 1:n.end_lineno]) for n in top)
        chunks.append({"file": path, "name": "<module>", "kind": "module",
                       "start": top[0].lineno, "end": top[-1].end_lineno, "code": code})
    return chunks


def chunk_repo(folder: str) -> list[dict]:
    root = Path(folder).resolve()
    if not root.is_dir():
        raise ValueError(f"Not a folder: {folder}")
    chunks = []
    for file in sorted(root.rglob("*")):
        suffix = file.suffix.lower()
        if suffix not in {".py", *GRAMMARS, *TEXT} or not file.is_file() or ".min." in file.name:
            continue
        if SKIP & set(file.relative_to(root).parts):
            continue
        try:
            chunks += chunk_file(file, root)
        except (SyntaxError, UnicodeDecodeError, ValueError, OSError) as error:
            print(f"Skipped {file}: {error}")
    return chunks


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('Usage: python -m src.chunker "PATH_TO_REPO"')
    sys.stdout.reconfigure(encoding="utf-8")
    result = chunk_repo(sys.argv[1])
    Path("chunks.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(result)} chunks saved to chunks.json\n")
    for c in result[:15]:
        print(f"{c['file']}:{c['start']}-{c['end']}  {c['kind']}  {c['name']}")