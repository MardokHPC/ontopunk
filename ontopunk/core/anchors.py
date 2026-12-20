"""Anchor grammar, LF-normalized content hashes and symbol resolution."""

from __future__ import annotations

import ast
import hashlib
import re

from . import model


def normalize_lf(data):
    """Replace CRLF byte pairs with LF; lone CR bytes are left alone."""
    return data.replace(b"\r\n", b"\n")


def hash_bytes(data):
    """First 12 lowercase hex of sha256 over LF-normalized bytes."""
    return hashlib.sha256(normalize_lf(data)).hexdigest()[:12]


def parse_anchor(text):
    """Parse ``<path>`` or ``<path>#<symbol>``; raise ValueError(reason) when invalid."""
    if not text:
        raise ValueError("empty anchor")
    if "#" in text:
        path, symbol = text.split("#", 1)
        if "#" in symbol:
            raise ValueError("invalid symbol")
        if symbol == "":
            raise ValueError("empty symbol")
        if model.SYMBOL_PATTERN.match(symbol) is None:
            raise ValueError("invalid symbol")
    else:
        path, symbol = text, None
    if path == "":
        raise ValueError("empty path")
    if "\\" in path:
        raise ValueError("backslash")
    if path.startswith("/"):
        raise ValueError("leading slash")
    if ":" in path:
        raise ValueError("colon in path")
    for char in path:
        if ord(char) < 32 or ord(char) == 127:
            raise ValueError("control character")
    for segment in path.split("/"):
        if segment == "":
            raise ValueError("empty path segment")
        if segment in (".", ".."):
            raise ValueError("dot segment")
    return model.Anchor(text, path, symbol)


def symbol_resolves(path, data, symbol):
    """Resolve a symbol anchor against file bytes (Python AST, then word boundary)."""
    last = symbol.split(".")[-1]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    if path.lower().endswith(".py"):
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            return _word_match(text, last)
        return _resolve_ast(tree, symbol.split("."))
    return _word_match(text, last)


def _word_match(text, name):
    return re.search(r"\b" + re.escape(name) + r"\b", text) is not None


def _target_names(node):
    if isinstance(node, ast.Name):
        return [node.id]
    if isinstance(node, (ast.Tuple, ast.List)):
        names = []
        for element in node.elts:
            names.extend(_target_names(element))
        return names
    if isinstance(node, ast.Starred):
        return _target_names(node.value)
    return []


def _statement_definition(statement):
    """Return (defined names, can contain nested definitions) for one body statement."""
    if isinstance(statement, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
        return [statement.name], isinstance(statement, ast.ClassDef)
    if isinstance(statement, ast.Assign):
        names = []
        for target in statement.targets:
            names.extend(_target_names(target))
        return names, False
    if isinstance(statement, ast.AnnAssign):
        return _target_names(statement.target), False
    return [], False


def _resolve_ast(tree, parts):
    scope_body = tree.body
    found_class = None
    for index, part in enumerate(parts):
        match = None
        match_can_descend = False
        for statement in scope_body:
            names, can_descend = _statement_definition(statement)
            if part in names:
                match = statement
                match_can_descend = can_descend
                break
        if match is None:
            return False
        found_class = match
        if index < len(parts) - 1:
            if not match_can_descend:
                return False
            scope_body = found_class.body
    return True
