"""Run AI-written pandas code safely.

The model writes short pandas snippets to answer questions. Before running one we
parse it and reject anything outside plain data analysis: imports, dunder access,
file or network I/O, and dynamic code execution. The code only sees copies of the
user's own dataframes, plus pandas and numpy.
"""
import ast

import numpy as np
import pandas as pd

ALLOWED_BUILTINS = {
    name: __builtins__[name] if isinstance(__builtins__, dict) else getattr(__builtins__, name)
    for name in [
        "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float", "int", "isinstance", "len",
        "list", "map", "max", "min", "range", "round", "set", "sorted", "str", "sum", "tuple", "zip",
    ]
}
BLOCKED_NAMES = {
    "open", "exec", "eval", "compile", "globals", "locals", "vars", "getattr", "setattr", "delattr",
    "input", "breakpoint", "exit", "quit", "help", "memoryview", "type", "object", "super", "classmethod",
    "staticmethod", "property", "os", "sys", "subprocess", "importlib", "builtins",
}
BLOCKED_ATTRS = {"eval", "query", "pipe", "apply_along_axis", "load", "save", "savez", "fromfile", "tofile",
                 "memmap", "system", "popen", "ctypeslib", "lib"}
SAFE_TO_ATTRS = {"to_dict", "to_list", "to_frame", "to_period", "to_datetime", "to_numeric", "to_timestamp",
                 "to_timedelta", "to_numpy", "tolist", "to_string", "to_markdown"}


class UnsafeCode(ValueError):
    pass


def check_code(code: str) -> ast.Module:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise UnsafeCode(f"Syntax error: {e}") from e
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal, ast.AsyncFunctionDef,
                             ast.ClassDef, ast.With, ast.AsyncWith, ast.Try, ast.Raise, ast.Delete,
                             ast.While)):  # while loops could spin forever; pandas never needs them
            raise UnsafeCode(f"'{type(node).__name__}' is not allowed")
        if isinstance(node, ast.Name) and (node.id in BLOCKED_NAMES or node.id.startswith("__")):
            raise UnsafeCode(f"Use of '{node.id}' is not allowed")
        if isinstance(node, ast.Attribute):
            attr = node.attr
            if attr.startswith("_") or attr in BLOCKED_ATTRS:
                raise UnsafeCode(f"Attribute '{attr}' is not allowed")
            if (attr.startswith("to_") or attr.startswith("read_")) and attr not in SAFE_TO_ATTRS:
                raise UnsafeCode(f"File access ('{attr}') is not allowed")
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and "__" in node.value:
            raise UnsafeCode("Strings containing '__' are not allowed")
    return tree


def run_code(code: str, frames: dict[str, pd.DataFrame]) -> dict:
    """Execute checked code. It must assign `result`; it may assign `chart`."""
    tree = check_code(code)
    env = {"__builtins__": ALLOWED_BUILTINS, "pd": pd, "np": np}
    env.update({name: df.copy() for name, df in frames.items()})
    exec(compile(tree, "<aankdo-analysis>", "exec"), env)  # noqa: S102 - code validated above
    if "result" not in env:
        raise ValueError("The analysis code did not set `result`")
    return {"result": env["result"], "chart": env.get("chart")}
