"""
Smart Traffic System - Main Application Entry Point
FastAPI Backend for AI Traffic Prediction & Smart Routing (A*-OSM)
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
import time
from pathlib import Path
import sys

# Add parent directory to path
sys.path.append(str(Path(__file__).parent))

# Initialize logging FIRST (before other imports)
from app.core.logging import setup_logging, get_logger
setup_logging()
logger = get_logger(__name__)

from app.core.config import settings
from app.core.startup_validation import enforce_strict_mode_or_exit
from app.middleware import RequestIdMiddleware

# ============================================================================
# STRICT_REAL_MODE Validation - Runs before app creation
# ============================================================================
# If STRICT_REAL_MODE=true and DB or ML fails, application exits here
_startup_results = enforce_strict_mode_or_exit(settings)

# ============================================================================
# OSM Graph Initialization (A*-OSM Routing Engine)
# ============================================================================
_osm_graph_ready = False
_osm_graph_stats = {}

if settings.ROUTING_ENGINE == "A_STAR_OSM":
    logger.info("Initializing A*-OSM routing engine...")
    
    # Resolve OSM file path relative to backend directory
    backend_dir = Path(__file__).parent
    osm_file = backend_dir / settings.OSM_FILE_PATH
    cache_file = backend_dir / settings.OSM_GRAPH_CACHE_PATH
    
    logger.info(f"OSM file path: {osm_file}")
    logger.info(f"Cache file path: {cache_file}")
    
    if not osm_file.exists():
        error_msg = f"OSM file not found: {osm_file}"
        logger.error(error_msg)
        if settings.STRICT_REAL_MODE:
            print(f"\n{'='*80}")
            print("❌ STARTUP FAILED: OSM file required for A_STAR_OSM routing engine")
            print(f"{'='*80}")
            print(f"\n   Missing file: {osm_file}")
            print(f"\n   Solutions:")
            print(f"   1. Ensure hcmc_10streets.osm exists at: {osm_file}")
            print(f"   2. Set ROUTING_ENGINE=LEGACY to use database routing")
            print(f"   3. Set STRICT_REAL_MODE=false to allow fallback")
            print(f"\n{'='*80}\n")
            sys.exit(1)
    else:
        try:
            from app.services.osm_graph_builder import init_osm_graph
            from app.services.astar_osm_router import init_astar_router
            
            graph, spatial_index = init_osm_graph(
                osm_file_path=str(osm_file),
                cache_path=str(cache_file)
            )
            
            # Initialize the router
            router = init_astar_router(graph)
            
            _osm_graph_ready = True
            _osm_graph_stats = {
                "nodes": len(graph.nodes),
                "edges": graph.edge_count,
                "indexed_nodes": len(graph.node_ids)
            }
            
            logger.info(
                "A*-OSM routing engine ready",
                extra=_osm_graph_stats
            )
            
        except Exception as e:
            error_msg = f"Failed to build OSM graph: {e}"
            logger.exception(error_msg)
            if settings.STRICT_REAL_MODE:
                print(f"\n{'='*80}")
                print("❌ STARTUP FAILED: Could not build OSM graph")
                print(f"{'='*80}")
                print(f"\n   Error: {e}")
                print(f"\n{'='*80}\n")
                sys.exit(1)
else:
    logger.info(f"Using LEGACY routing engine (ROUTING_ENGINE={settings.ROUTING_ENGINE})")

# Import API router AFTER OSM initialization
from app.api.v1 import api_router

# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-Powered Traffic Prediction & Smart Routing System",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json"
)

# Request ID Middleware (FIRST - so all logs have request_id)
app.add_middleware(RequestIdMiddleware)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,  # Disable credentials for demo
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request timing middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


# Validation exception handler
from fastapi.exceptions import RequestValidationError

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning(
        "Validation error",
        extra={
            "url": str(request.url),
            "method": request.method,
            "errors": exc.errors()
        }
    )
    
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "message": "Validation error",
            "errors": exc.errors()
        }
    )


# Exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(
        "Unhandled exception",
        extra={
            "url": str(request.url),
            "method": request.method,
            "client_host": request.client.host if request.client else None
        },
        exc_info=exc
    )
    
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": "Internal server error",
            "detail": str(exc) if settings.DEBUG else "An error occurred"
        }
    )


# Root endpoint
@app.get("/")
async def root():
    return {
        "message": "Welcome to Smart Traffic System API",
        "version": settings.APP_VERSION,
        "docs": "/api/docs",
        "status": "operational"
    }


# Health check endpoint
@app.get("/health")
async def health_check():
    """
    Health check endpoint with ML model and routing engine status.
    
    Returns:
        - status: overall health status
        - ml_models: ML model readiness information
        - routing_engine: A*-OSM graph status
        - timestamp: current server time
        - version: API version
        - strict_mode: STRICT_REAL_MODE status
    """
    from app.services.traffic_prediction_service import get_prediction_service
    
    ml_service = get_prediction_service()
    ml_ready = ml_service.is_ready()
    ml_info = ml_service.get_model_info()
    
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "version": settings.APP_VERSION,
        "strict_mode": {
            "enabled": settings.STRICT_REAL_MODE,
            "db_validated": _startup_results.get('db_ok', False) if settings.STRICT_REAL_MODE else None,
            "ml_validated": _startup_results.get('ml_ok', False) if settings.STRICT_REAL_MODE else None
        },
        "routing_engine": {
            "type": settings.ROUTING_ENGINE,
            "osm_graph_ready": _osm_graph_ready,
            "graph_stats": _osm_graph_stats if _osm_graph_ready else None
        },
        "ml_models": {
            "ready": ml_ready,
            "status": ml_info.get("status", "unknown"),
            "message": ml_info.get("message", "")
        }
    }


# Include API routers
app.include_router(api_router, prefix="/api/v1")
logger.info(
        "Starting Smart Traffic System",
        extra={
            "host": settings.HOST,
            "port": settings.PORT,
            "debug": settings.DEBUG,
            "environment": settings.ENVIRONMENT
        }
    )
    
    

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info"
    )
