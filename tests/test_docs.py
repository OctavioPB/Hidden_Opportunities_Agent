"""
The documentation is checked against the code, so it cannot drift silently.

Covers README.md and docs/*.md: relative links and anchors, images, file paths,
API endpoints, `from x import y` snippets, script flags, environment variables
and the counts of routers, pages and tables.

A failure means the text and the code disagree: fix whichever one is wrong.
"""

import ast
import importlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest

ROOT = Path(__file__).parent.parent
DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
IDS = [d.relative_to(ROOT).as_posix() for d in DOCS]

# Folders that exist only after running the app, and files git does not hold
_RUNTIME = ("data/", "logs/", ".env", "coverage", "dist/", "node_modules/")


def _text(doc: Path) -> str:
    return doc.read_text(encoding="utf-8")


def _fences(text: str) -> list[tuple[str, str]]:
    """(language, body) of every fenced code block, read line by line so that blocks
    with and without a language cannot pair up with each other's fences."""
    blocks, lang, body = [], None, []
    for line in text.splitlines():
        if line.startswith("```"):
            if lang is None:
                lang, body = line[3:].strip().lower(), []
            else:
                blocks.append((lang, "\n".join(body)))
                lang = None
        elif lang is not None:
            body.append(line)
    return blocks


def _outside_code(text: str) -> str:
    """The prose of a document: fenced code blocks removed."""
    prose, inside = [], False
    for line in text.splitlines():
        if line.startswith("```"):
            inside = not inside
        elif not inside:
            prose.append(line)
    return "\n".join(prose)


def _slug(heading: str) -> str:
    """GitHub's anchor for a heading."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def _anchors(path: Path) -> set[str]:
    return {_slug(h) for h in re.findall(r"^#+ (.+)$", _outside_code(_text(path)), re.M)}


# ── Links, anchors and images ─────────────────────────────────────────────────

@pytest.mark.parametrize("doc", DOCS, ids=IDS)
def test_links_images_and_anchors_resolve(doc):
    broken = []
    for target in re.findall(r"\]\(([^)\s]+)\)", _outside_code(_text(doc))):
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        path, _, anchor = target.partition("#")
        dest = (doc.parent / path).resolve() if path else doc
        if not dest.exists():
            broken.append(target)
        elif anchor and dest.suffix == ".md" and anchor not in _anchors(dest):
            broken.append(target)
    assert not broken, f"broken links in {doc.name}: {broken}"


# ── File paths ────────────────────────────────────────────────────────────────

_PATH = re.compile(
    r"`((?:[\w.-]+/)+[\w.-]+\.(?:py|tsx?|md|MD|jsonl?|ya?ml|toml|css|bat|ps1|txt|sh)|"
    r"(?:src|backend|scripts|frontend|tests|docs|planning|\.github)/[\w./-]*)`"
)


@pytest.mark.parametrize("doc", DOCS, ids=IDS)
def test_file_paths_exist(doc):
    missing = []
    for path in set(_PATH.findall(_outside_code(_text(doc)))):
        if path.startswith(_RUNTIME) or any(c in path for c in "*<>{}"):
            continue
        # a bare folder or file is relative to the repository root or to the document
        if not (ROOT / path).exists() and not (doc.parent / path).exists():
            missing.append(path)
    assert not missing, f"{doc.name} names paths that do not exist: {sorted(missing)}"


# ── API endpoints ─────────────────────────────────────────────────────────────

def _api_operations() -> set[tuple[str, str]]:
    from backend.main import app

    return {
        (method.upper(), re.sub(r"\{[^}]+\}", "{}", path))
        for path, item in app.openapi()["paths"].items()
        for method in item
    }


@pytest.mark.parametrize("doc", DOCS, ids=IDS)
def test_documented_endpoints_exist(doc):
    operations = _api_operations()
    missing = []
    for method, path in re.findall(r"\b(GET|POST|PUT|PATCH|DELETE) (/api/[\w/{}:.-]*)", _text(doc)):
        normal = re.sub(r"(\{[^}]+\}|:\w+)", "{}", path.rstrip("/"))
        if (method, normal) not in operations:
            missing.append(f"{method} {path}")
    assert not missing, f"{doc.name} documents endpoints that do not exist: {missing}"


# ── Python snippets ───────────────────────────────────────────────────────────

def _python_blocks(text: str) -> list[str]:
    return [body for lang, body in _fences(text) if lang == "python"]


@pytest.mark.parametrize("doc", DOCS, ids=IDS)
def test_documented_imports_exist(doc):
    wrong = []
    for block in _python_blocks(_text(doc)):
        try:
            tree = ast.parse(block)
        except SyntaxError:
            wrong.append(f"snippet does not parse: {block.splitlines()[0]!r}")
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in {
                "src", "backend", "scripts", "config",
            }:
                try:
                    module = importlib.import_module(node.module)
                except ImportError:
                    wrong.append(f"module {node.module}")
                    continue
                wrong += [f"{node.module}.{a.name}" for a in node.names if not hasattr(module, a.name)]
    assert not wrong, f"{doc.name} shows code that cannot run: {wrong}"


# ── Script flags and environment variables ────────────────────────────────────

@pytest.mark.parametrize("doc", DOCS, ids=IDS)
def test_documented_script_flags_exist(doc):
    wrong = []
    for lang, block in _fences(_text(doc)):
        if lang not in ("bash", "sh", "powershell", ""):
            continue
        for command in re.finditer(r"python scripts/(\w+)\.py([^\n]*(?:\n[ \t]+[^\n]*)*)", block):
            script = ROOT / "scripts" / f"{command.group(1)}.py"
            if not script.exists():
                wrong.append(f"{command.group(1)}.py")
                continue
            source = script.read_text(encoding="utf-8")
            wrong += [
                f"{script.name} {flag}"
                for flag in re.findall(r"(?<![\w-])(--[a-z][a-z-]+)", command.group(2))
                if f'"{flag}"' not in source
            ]
    assert not wrong, f"{doc.name} documents options that do not exist: {sorted(set(wrong))}"


def _env_names_read() -> set[str]:
    names: set[str] = set()
    for path in [ROOT / "config.py", *(ROOT / "src").rglob("*.py")]:
        names |= set(re.findall(r'(?:getenv|environ\.get|_secret)\(\s*"(\w+)"', path.read_text(encoding="utf-8")))
    return names


@pytest.mark.parametrize("doc", DOCS, ids=IDS)
def test_documented_environment_variables_are_read(doc):
    declared = set(re.findall(
        r"^(?:#\s*)?([A-Z][A-Z0-9_]{3,})=",
        "\n".join(body for lang, body in _fences(_text(doc)) if lang in ("dotenv", "env", "bash", "")),
        re.M,
    ))
    unread = declared - _env_names_read() - {"PATH", "CI"}
    assert not unread, f"{doc.name} documents variables the code never reads: {sorted(unread)}"


# ── Counts ────────────────────────────────────────────────────────────────────

def _counts() -> dict[str, int]:
    schema = (ROOT / "src" / "db" / "schema.py").read_text(encoding="utf-8")
    init = schema.split("def migrate_db")[0]
    return {
        "routers": len([p for p in (ROOT / "backend" / "routers").glob("*.py") if p.stem != "__init__"]),
        "pages": len(list((ROOT / "frontend" / "src" / "pages").glob("*Page.tsx"))),
        "tables": len(re.findall(r"CREATE TABLE IF NOT EXISTS", init)),
    }


@pytest.mark.parametrize("doc", DOCS, ids=IDS)
def test_counts_match_the_code(doc):
    actual = _counts()
    wrong = [
        f"{number} {noun} (code has {actual[noun]})"
        for number, noun in re.findall(r"\b(\d+)(?:[ -])(routers|pages|tables)\b(?!\s+per)", _text(doc))
        if int(number) != actual[noun]
    ]
    assert not wrong, f"{doc.name}: {wrong}"


# ── Log files ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("doc", DOCS, ids=IDS)
def test_documented_log_files_are_written_by_the_code(doc):
    code = "\n".join(p.read_text(encoding="utf-8") for p in [ROOT / "config.py", *(ROOT / "src").rglob("*.py")])
    wrong = [
        name for name in set(re.findall(r"\b([\w-]+\.jsonl)\b", _text(doc)))
        if f'"{name}"' not in code
    ]
    assert not wrong, f"{doc.name} names log files the code does not write: {sorted(wrong)}"
