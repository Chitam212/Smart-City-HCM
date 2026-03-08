"""API v1 Router"""

from fastapi import APIRouter
from app.core.config import settings

# Import routers based on routing engine
from .endpoints import traffic, incidents

# Use A*-OSM routing by default, fall back to legacy if configured
if settings.ROUTING_ENGINE == "A_STAR_OSM":
    from .endpoints import routing_v2 as routing
else:
    from .endpoints import routing

api_router = APIRouter()

# Include endpoint routers
api_router.include_router(traffic.router, prefix="/traffic", tags=["Traffic Prediction"])
api_router.include_router(routing.router, prefix="/routing", tags=["Smart Routing"])
api_router.include_router(incidents.router, prefix="/incidents", tags=["Incidents"])

@api_router.get("/")
async def api_root():
    return {
        "message": "Smart Traffic System API v1",
        "routing_engine": settings.ROUTING_ENGINE,
        "endpoints": {
            "traffic": "/api/v1/traffic",
            "routing": "/api/v1/routing",
            "incidents": "/api/v1/incidents"
        }
    }
