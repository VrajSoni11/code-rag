"""Phase 1: split a Python repo into functions, methods and classes."""
import ast
import json
import sys
import warnings
from pathlib import Path

SKIP = {".git", ".venv", "venv", "env", "__pycache__", "node_modules", "build", "dist", "site-packages"}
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


def chunk_file(file: Path, root: Path) -> list[dict]:
    source = file.read_text(encoding="utf-8-sig")  # also normalises line endings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        tree = ast.parse(source)
    lines = source.split("\n")
    path = file.relative_to(root).as_posix()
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
    for file in sorted(root.rglob("*.py")):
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
