# Purpose: Quick health check: every .py file compiles and every function has a docstring.
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {"__pycache__", ".git", "dist", "reference", "venv", ".venv", "env", "node_modules"}


def python_files():
    """Yield every project .py file, skipping caches, git data and virtual environments."""
    for path in sorted(ROOT.rglob("*.py")):
        if not any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            yield path


def check_file(path):
    """Return (problems, function_count) for one file: syntax errors and missing docstrings."""
    relative = path.relative_to(ROOT)
    problems = []
    source = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        return [f"{relative}:{exc.lineno}: SYNTAX ERROR: {exc.msg}"], 0
    function_count = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function_count += 1
            if not ast.get_docstring(node):
                problems.append(f"{relative}:{node.lineno}: function '{node.name}' has no docstring")
    head = "\n".join(source.splitlines()[:12])
    if "Purpose:" not in head:
        problems.append(f"{relative}: no 'Purpose:' line in the first 12 lines")
    return problems, function_count


def main():
    """Check all files, print every problem, and exit with 1 if anything was found."""
    all_problems = []
    files = 0
    functions = 0
    for path in python_files():
        problems, count = check_file(path)
        files += 1
        functions += count
        all_problems.extend(problems)
    for line in all_problems:
        print(line)
    print(f"\nChecked {files} files and {functions} functions: {len(all_problems)} problem(s).")
    sys.exit(1 if all_problems else 0)


if __name__ == "__main__":
    main()