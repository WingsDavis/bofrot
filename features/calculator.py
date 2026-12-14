"""A safe calculator for "what's 45 * 12", "15% of 200", "square root of 81".

Never uses eval. The sentence is turned into a maths expression, parsed into
a syntax tree with Python's `ast` module (parsing runs no code), and that
tree is walked by hand: only numbers, + - * / // % ** and a short list of
maths functions are allowed. Anything else is rejected. Huge powers and
results are refused so nothing can hang the UI thread.
"""
from __future__ import annotations

import ast
import math
import operator
import re


class CalcError(ValueError):
    pass


_FUNCS = {"sqrt": math.sqrt, "sin": lambda x: math.sin(math.radians(x)), "cos": lambda x: math.cos(math.radians(x)),
          "tan": lambda x: math.tan(math.radians(x)), "log": math.log10, "ln": math.log, "abs": abs,
          "round": round, "floor": math.floor, "ceil": math.ceil}
_CONSTS = {"pi": math.pi, "e": math.e}
_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
MAX_EXPONENT = 1000
MAX_RESULT = 1e100

# Word maths -> symbols. Order matters (longest phrases first).
_WORDS = [
    (r"\bsquare root of\b", "sqrt "), (r"\bcube root of\b", "cbrt "), (r"\broot of\b", "sqrt "),
    (r"\bto the power of\b", "**"), (r"\braised to\b", "**"), (r"\bpower\b", "**"),
    (r"\bmultiplied by\b", "*"), (r"\btimes\b", "*"), (r"\bdivided by\b", "/"), (r"\bover\b", "/"),
    (r"\bplus\b", "+"), (r"\badd\b", "+"), (r"\bminus\b", "-"), (r"\bsubtract\b", "-"), (r"\bmod(?:ulo)?\b", "%"),
    (r"\bsquared\b", "**2"), (r"\bcubed\b", "**3"),
]
_PREFIX = re.compile(r"^(?:what'?s|what is|whats|calculate|calc|compute|work out|how much is|solve|evaluate|"
                     r"can you (?:calculate|work out|tell me)|tell me)\s+", re.I)


def to_expression(text: str) -> str | None:
    """A sentence -> a maths expression string, or None if it isn't maths."""
    t = text.strip().lower().rstrip("?.! =")
    t = _PREFIX.sub("", t)
    t = re.sub(r"^(?:what'?s|what is)\s+", "", t)
    t = t.replace("×", "*").replace("÷", "/").replace("−", "-")
    if not re.search(r"\d", t):
        return None
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)                         # 1,000 -> 1000
    # "15% of 200" -> (15/100)*200, "20%" -> (20/100)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s*of\b", r"(\1/100)*", t)
    # "50 + 10%" means add 10% of 50 (like a pocket calculator)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*([+\-])\s*(\d+(?:\.\d+)?)\s*(?:%|percent\b)", r"(\1*(1\2\3/100))", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|percent\b)", r"(\1/100)", t)
    for pattern, repl in _WORDS:
        t = re.sub(pattern, repl, t)
    t = re.sub(r"(?<=[\d)\s])x(?=[\s\d(])", "*", t)                  # 3 x 4
    t = t.replace("^", "**")
    t = re.sub(r"\b(sqrt|cbrt|sin|cos|tan|log|ln|abs|round|floor|ceil)\s+(-?\d+(?:\.\d+)?)", r"\1(\2)", t)
    if re.search(r"[^\d\s.+\-*/%()a-z]", t):
        return None
    words = set(re.findall(r"[a-z]+", t))
    if words - set(_FUNCS) - set(_CONSTS) - {"cbrt"}:
        return None                                                    # leftover words: not maths
    if not re.search(r"[+\-*/%]|\b(?:sqrt|cbrt|sin|cos|tan|log|ln|abs|round|floor|ceil)\(", t):
        return None                                                    # a bare number isn't a sum
    return t.strip()


def evaluate(expr: str) -> float | int:
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise CalcError("I couldn't read that sum") from exc
    return _walk(tree.body)


def _walk(node: ast.AST) -> float | int:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        left, right = _walk(node.left), _walk(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > MAX_EXPONENT or (abs(left) > 1 and abs(right) * math.log10(abs(left)) > 100)):
            raise CalcError("too big")
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise ZeroDivisionError
        result = _BIN[type(node.op)](left, right)
        if isinstance(result, complex):
            raise CalcError("no real answer")
        if abs(result) > MAX_RESULT:
            raise CalcError("too big")
        return result
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_walk(node.operand))
    if isinstance(node, ast.Name) and node.id in _CONSTS:
        return _CONSTS[node.id]
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and len(node.args) == 1
            and not node.keywords and (node.func.id in _FUNCS or node.func.id == "cbrt")):
        x = _walk(node.args[0])
        if node.func.id == "cbrt":
            return math.copysign(abs(x) ** (1 / 3), x)
        if node.func.id in ("sqrt", "log", "ln") and x < 0 or node.func.id in ("log", "ln") and x == 0:
            raise CalcError("no real answer")
        return _FUNCS[node.func.id](x)
    raise CalcError("I can only do maths")


def format_number(x: float | int) -> str:
    if isinstance(x, float):
        if x.is_integer() and abs(x) < 1e15:
            x = int(x)
        else:
            s = f"{x:.10g}"
            if "e" in s:
                return s
            whole, _, frac = s.partition(".")
            sign = "-" if whole.startswith("-") else ""
            return f"{sign}{int(whole.lstrip('-')):,}" + (f".{frac}" if frac else "")
    return f"{x:,}"


def display(text: str) -> str:
    """The sum as the user wrote it, tidied: "45*12" -> "45 × 12"."""
    t = _PREFIX.sub("", text.strip().rstrip("?.! ="))
    t = re.sub(r"^(?:what'?s|what is)\s+", "", t, flags=re.I)
    t = t.replace("**", "^")
    t = re.sub(r"\s*\*\s*", " × ", t)
    t = re.sub(r"(?<=[\d)])\s*/\s*(?=[\d(])", " ÷ ", t)
    t = re.sub(r"(?<=\d)\s*([+\-])\s*(?=\d)", r" \1 ", t)
    return re.sub(r"\s+", " ", t).strip()


def calculate(text: str) -> tuple[str, str] | None:
    """-> (the sum as written, answer) or None if it isn't a sum.
    Raises CalcError or ZeroDivisionError for sums that have no answer."""
    expr = to_expression(text)
    if expr is None:
        return None
    return display(text), format_number(evaluate(expr))
