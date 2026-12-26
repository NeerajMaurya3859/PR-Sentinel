"""Name the Python functions and classes that a change falls inside. Parses, never runs."""
import ast
import warnings

DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def changed_symbols(source: bytes, lines: frozenset[int]) -> list[str]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []

    spans: list[tuple[int, int, str]] = []

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, DEFINITIONS):
                name = prefix + child.name
                start = min([child.lineno] + [d.lineno for d in child.decorator_list])
                spans.append((start, child.end_lineno or child.lineno, name))
                visit(child, name + ".")
            else:
                visit(child, prefix)

    try:
        visit(tree, "")
    except RecursionError:
        return []

    found = set()
    for line in lines:
        holding = [s for s in spans if s[0] <= line <= s[1]]
        if holding:  # the smallest span is the innermost definition
            found.add(min(holding, key=lambda s: s[1] - s[0])[2])
    return sorted(found)
