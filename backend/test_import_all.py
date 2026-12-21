import sys
sys.path.insert(0, ".")
import app.models.gamification as gm
import app.services.gamification_service as gs
import app.schemas.gamification as gsch
import app.api.v1.gamification as ga
print("gamification imports ok")
print("models:", [x for x in dir(gm) if not x.startswith("_")][:5])
print("service:", [x for x in dir(gs) if not x.startswith("_")][:5])
print("schemas:", [x for x in dir(gsch) if not x.startswith("_")][:5])
print("api:", [x for x in dir(ga) if not x.startswith("_")][:5])
