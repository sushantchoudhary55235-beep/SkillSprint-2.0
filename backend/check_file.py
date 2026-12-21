import os
from pathlib import Path
root = Path(".")
for p in [Path("tests/test_gamification.py"), Path("test_gamification.py")]:
    print(p, os.path.exists(str(p)))
    if os.path.exists(str(p)):
        print("found", p)
