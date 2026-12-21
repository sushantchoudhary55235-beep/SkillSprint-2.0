import ast
import sys
from pathlib import Path
target = Path("tests/test_gamification.py")
with open(target, "r", encoding="utf-8") as f:
    src = f.read()
try:
    ast.parse(src)
    print("parse ok")
except SyntaxError as e:
    print("parse error:", e)
    print("line:", e.lineno, "col:", e.offset)
    lines = src.splitlines()
    print(repr(lines[e.lineno-1] if e.lineno-1 < len(lines) else ""))
    for j in range(max(0, e.lineno-6), min(len(lines), e.lineno+3)):
        print(j+1, repr(lines[j]))
