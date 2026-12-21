import sys, re, pathlib
p = pathlib.Path('tests/conftest.py')
s = p.read_text()
s2 = re.sub(r'\n {16}', '\n                ', s)
p.write_text(s2)
print('wrote conftest_fix; printed tail:')
print(s2[-1200:])
