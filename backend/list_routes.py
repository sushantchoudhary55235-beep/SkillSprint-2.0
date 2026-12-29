import sys
sys.path.insert(0, ".")
from app.main import app
for route in app.routes:
    if hasattr(route, "methods"):
        print(f"{','.join(route.methods):6} {route.path}")
