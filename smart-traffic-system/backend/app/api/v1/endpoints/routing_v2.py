"""
Smart Routing API Endpoints (A*-OSM Version)
Handles intelligent route finding with real OSM road network.

Supports two routing engines:
- A_STAR_OSM: Real road network from OSM (default)
- LEGACY: Database segment-based routing
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from datetime import datetime, timedelta
import json
import math
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.logging import get_logger
from app.core.config import settings
from app.schemas.routing import (
    RouteRequest,
    RouteResponse,
    RouteInfo,
    RouteGeometryItem,
    RouteSegment,
    AlternativeRoutesRequest,
    RoadStatusResponse
)
from app.models.traffic import RoadSegment

router = APIRouter()
logger = get_logger(__name__)


def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate distance between two coordinates using Haversine formula.
    Returns distance in kilometers.
    """
    R = 6371  # Earth's radius in km
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance = R * c
    
    return distance


# =============================================================================
# A*-OSM Routing Functions
# =============================================================================

def route_with_astar_osm(
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
    departure_time: Optional[datetime] = None
) -> dict:
    """
    Route using A* on OSM road network.
    
    Returns:
        dict with success, route info, or error
    """
    from app.services.astar_osm_router import get_astar_router
    from app.services.osm_graph_builder import is_graph_initialized
    
    if not is_graph_initialized():
        return {
            "success": False,
            "error": "OSM graph not initialized",
            "reason": "graph_not_ready"
        }
    
    router = get_astar_router()
    result = router.find_route(
        start_lat=origin_lat,
        start_lon=origin_lon,
        end_lat=dest_lat,
        end_lon=dest_lon,
        departure_time=departure_time
    )
    
    if not result.success:
        return {
            "success": False,
            "error": result.error,
            "reason": result.error.split(":")[0] if result.error else "routing_error"
        }
    
    # Convert RouteResult to API response format
    route_geometry = []
    segments = []
    
    for seg in result.segments:
        # Route geometry for frontend (Leaflet coords [lat, lon])
        route_geometry.append({
            "segment_id": seg.segment_id,
            "road_name": seg.road_name,
            "coords": seg.coords,  # Already [[lat, lon], ...]
            "traffic_level": seg.traffic_level,
            "predicted_speed": seg.predicted_speed,
            "distance_m": seg.distance_m,
            "duration_s": seg.duration_s,
            "congestion_probability": _level_to_probability(seg.traffic_level)
        })
        
        # Route segments for detailed info
        segments.append({
            "segment_id": seg.segment_id,
            "name": seg.road_name,
            "distance_km": round(seg.distance_m / 1000, 3),
            "max_speed": seg.predicted_speed,  # Use predicted as effective max
            "predicted_speed": seg.predicted_speed,
            "predicted_traffic_level": seg.traffic_level,
            "has_incident": False,
            "incidents": [],
            "arrival_time": None
        })
    
    total_distance_km = result.total_distance_m / 1000
    total_duration_min = result.total_duration_s / 60
    
    arrival_time = departure_time + timedelta(seconds=result.total_duration_s) if departure_time else None
    
    return {
        "success": True,
        "segments": segments,
        "route_geometry": route_geometry,
        "total_distance_km": round(total_distance_km, 2),
        "estimated_time_min": round(total_duration_min, 1),
        "departure_time": departure_time.isoformat() if departure_time else None,
        "estimated_arrival_time": arrival_time.isoformat() if arrival_time else None,
        "prediction_based": True,
        "explanation": f"Route via A*-OSM: {len(result.path_node_ids)} nodes, {len(segments)} road segments"
    }


def _level_to_probability(level: str) -> float:
    """Convert traffic level to congestion probability."""
    mapping = {"low": 0.15, "medium": 0.4, "high": 0.7, "severe": 0.9}
    return mapping.get(level, 0.4)


def resolve_segment_to_coords(segment_id: str, db: Session) -> Optional[tuple]:
    """
    Resolve a segment ID to lat/lon coordinates.
    Uses startPoint, endPoint, or location centroid.
    
    Returns:
        (lat, lon) or None if not found
    """
    segment = db.query(RoadSegment).filter(RoadSegment.id == segment_id).first()
    
    if not segment:
        return None
    
    # Try startPoint first
    if segment.startPoint:
        try:
            geojson = json.loads(segment.startPoint)
            if 'coordinates' in geojson:
                lon, lat = geojson['coordinates']
                return (lat, lon)
        except (json.JSONDecodeError, KeyError, ValueError):
            pass
    
    # Try location (LineString centroid)
    if segment.location:
        try:
            geojson = json.loads(segment.location)
            if geojson.get('type') == 'LineString' and 'coordinates' in geojson:
                coords = geojson['coordinates']
                if coords:
                    # Use midpoint
                    mid_idx = len(coords) // 2
                    lon, lat = coords[mid_idx]
                    return (lat, lon)
        except (json.JSONDecodeError, KeyError, ValueError, IndexError):
            pass
    
    return None


# =============================================================================
# API Endpoints
# =============================================================================

@router.get("/segments")
async def get_all_segments(db: Session = Depends(get_db)):
    """
    Get all available road segments with their names.
    
    Returns:
    - List of segments with id and roadName for dropdown selection
    """
    try:
        segments = db.query(RoadSegment).order_by(RoadSegment.id).all()
        
        return {
            "success": True,
            "segments": [
                {
                    "id": seg.id,
                    "name": seg.roadName or seg.name or seg.id,
                    "maxSpeed": float(seg.maximumAllowedSpeed) if seg.maximumAllowedSpeed else 40.0
                }
                for seg in segments
            ]
        }
    except Exception as e:
        logger.error(f"Error fetching segments: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/find-nearest-segment")
async def find_nearest_segment(
    lat: float = Query(..., description="Latitude"),
    lon: float = Query(..., description="Longitude"),
    db: Session = Depends(get_db)
):
    """
    Find nearest road segment to given coordinates.
    
    Parameters:
    - lat: Latitude
    - lon: Longitude
    
    Returns:
    - Nearest segment with distance
    """
    try:
        segments = db.query(RoadSegment).all()
        
        if not segments:
            raise HTTPException(status_code=404, detail="No road segments found")
        
        nearest_segment = None
        min_distance = float('inf')
        
        for segment in segments:
            seg_lat = None
            seg_lon = None
            
            # Try startPoint first
            if segment.startPoint:
                try:
                    start_geojson = json.loads(segment.startPoint)
                    if 'coordinates' in start_geojson:
                        seg_lon, seg_lat = start_geojson['coordinates']
                except (json.JSONDecodeError, KeyError, ValueError):
                    pass
            
            # Fallback to location
            if seg_lat is None and segment.location:
                try:
                    location_geojson = json.loads(segment.location)
                    if location_geojson.get('type') == 'LineString' and 'coordinates' in location_geojson:
                        first_point = location_geojson['coordinates'][0]
                        seg_lon, seg_lat = first_point
                    elif location_geojson.get('type') == 'Point' and 'coordinates' in location_geojson:
                        seg_lon, seg_lat = location_geojson['coordinates']
                except (json.JSONDecodeError, KeyError, ValueError, IndexError):
                    pass
            
            if seg_lat is not None and seg_lon is not None:
                distance = calculate_distance(lat, lon, seg_lat, seg_lon)
                
                if distance < min_distance:
                    min_distance = distance
                    nearest_segment = {
                        "id": segment.id,
                        "name": segment.roadName or segment.name or segment.id,
                        "distance_km": round(distance, 3),
                        "lat": seg_lat,
                        "lon": seg_lon,
                        "maxSpeed": float(segment.maximumAllowedSpeed) if segment.maximumAllowedSpeed else 40.0
                    }
        
        if nearest_segment is None:
            raise HTTPException(status_code=404, detail="Could not find any segments with valid coordinates")
        
        return {
            "success": True,
            "nearest_segment": nearest_segment,
            "search_location": {"lat": lat, "lon": lon}
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in find_nearest_segment: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/find-nearest-node")
async def find_nearest_osm_node(
    lat: float = Query(..., description="Latitude"),
    lon: float = Query(..., description="Longitude")
):
    """
    Find nearest OSM graph node to given coordinates.
    Useful for debugging A*-OSM routing.
    
    Returns:
    - Nearest node with id, coordinates, and snap distance
    """
    from app.services.osm_graph_builder import is_graph_initialized, get_spatial_index, get_osm_graph
    
    if not is_graph_initialized():
        raise HTTPException(status_code=503, detail="OSM graph not initialized")
    
    try:
        spatial_index = get_spatial_index()
        graph = get_osm_graph()
        
        node_id, snap_dist = spatial_index.find_nearest_node(lat, lon)
        node = graph.nodes[node_id]
        
        return {
            "success": True,
            "nearest_node": {
                "id": node_id,
                "lat": node.lat,
                "lon": node.lon,
                "snap_distance_m": round(snap_dist, 2)
            },
            "search_location": {"lat": lat, "lon": lon},
            "graph_stats": {
                "total_nodes": len(graph.nodes),
                "total_edges": graph.edge_count
            }
        }
    except Exception as e:
        logger.error(f"Error finding nearest node: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/find-route", response_model=RouteResponse)
async def find_optimal_route(
    request: RouteRequest,
    db: Session = Depends(get_db)
):
    """
    Find optimal route from origin to destination.
    
    Supports two input modes:
    1. Coordinates (REQUIRED for A*-OSM): origin_lat, origin_lon, destination_lat, destination_lon
    2. Segment IDs (legacy only): origin="segment_001", destination="segment_002"
    
    Routing engine determined by ROUTING_ENGINE setting:
    - A_STAR_OSM: Real road network from OSM (requires coordinates)
    - LEGACY: Database segment-based routing
    
    Returns:
    - Optimal route with segments, distance, estimated time
    - route_geometry: Array of segments with coords in [[lat, lon], ...] format
    - If no route found: success=False, route=null, reason="no_path" | "snap_failed" | "graph_disconnected"
    """
    try:
        # =============================================================================
        # VALIDATION: Enforce input mode based on routing engine
        # =============================================================================
        has_coords = all([request.origin_lat, request.origin_lon, request.destination_lat, request.destination_lon])
        has_segment_ids = request.origin and request.destination
        
        # A*-OSM mode REQUIRES lat/lon coordinates
        if settings.ROUTING_ENGINE == "A_STAR_OSM":
            if not has_coords:
                error_msg = (
                    "❌ A*-OSM routing requires lat/lon coordinates. "
                    "Your request is missing origin_lat, origin_lon, destination_lat, destination_lon. "
                    "Please update frontend to send coordinates instead of segment IDs."
                )
                
                # If segment IDs were sent, make error more specific
                if has_segment_ids:
                    error_msg = (
                        f"❌ ROUTING_ENGINE=A_STAR_OSM requires lat/lon coordinates. "
                        f"You sent segment IDs ('{request.origin}' → '{request.destination}'). "
                        f"Please update frontend to send: origin_lat, origin_lon, destination_lat, destination_lon. "
                        f"Use findRouteByCoordinates() instead of findOptimalRoute()."
                    )
                
                logger.error("A*-OSM validation failed", extra={
                    "has_coords": has_coords,
                    "has_segment_ids": has_segment_ids,
                    "origin": request.origin,
                    "destination": request.destination
                })
                
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error": "invalid_input_mode",
                        "message": error_msg,
                        "required_fields": ["origin_lat", "origin_lon", "destination_lat", "destination_lon"],
                        "routing_engine": "A_STAR_OSM"
                    }
                )
        
        # Determine input mode and extract coordinates
        origin_lat = None
        origin_lon = None
        dest_lat = None
        dest_lon = None
        origin_str = ""
        dest_str = ""
        
        # Check if coordinates provided directly
        if has_coords:
            origin_lat = request.origin_lat
            origin_lon = request.origin_lon
            dest_lat = request.destination_lat
            dest_lon = request.destination_lon
            origin_str = f"{origin_lat:.6f},{origin_lon:.6f}"
            dest_str = f"{dest_lat:.6f},{dest_lon:.6f}"
            
        # Otherwise, resolve segment IDs to coordinates
        elif request.origin and request.destination:
            origin_str = request.origin
            dest_str = request.destination
            
            origin_coords = resolve_segment_to_coords(request.origin, db)
            if origin_coords is None:
                return RouteResponse(
                    success=False,
                    route=None,
                    origin=origin_str,
                    destination=dest_str,
                    mode=request.mode or "optimal",
                    generated_at=datetime.now(),
                    reason="invalid_origin",
                    explanation=f"Could not resolve origin segment '{request.origin}' to coordinates",
                    routing_engine=settings.ROUTING_ENGINE
                )
            
            dest_coords = resolve_segment_to_coords(request.destination, db)
            if dest_coords is None:
                return RouteResponse(
                    success=False,
                    route=None,
                    origin=origin_str,
                    destination=dest_str,
                    mode=request.mode or "optimal",
                    generated_at=datetime.now(),
                    reason="invalid_destination",
                    explanation=f"Could not resolve destination segment '{request.destination}' to coordinates",
                    routing_engine=settings.ROUTING_ENGINE
                )
            
            origin_lat, origin_lon = origin_coords
            dest_lat, dest_lon = dest_coords
        else:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Validation error",
                    "error": "Must provide either segment IDs (origin, destination) or coordinates (origin_lat, origin_lon, destination_lat, destination_lon)"
                }
            )
        
        logger.info("Route request", extra={
            "origin": origin_str,
            "destination": dest_str,
            "origin_coords": [origin_lat, origin_lon],
            "dest_coords": [dest_lat, dest_lon],
            "mode": request.mode,
            "engine": settings.ROUTING_ENGINE
        })
        
        departure_time = request.departure_time or datetime.now()
        
        # Route using appropriate engine
        if settings.ROUTING_ENGINE == "A_STAR_OSM":
            result = route_with_astar_osm(
                origin_lat=origin_lat,
                origin_lon=origin_lon,
                dest_lat=dest_lat,
                dest_lon=dest_lon,
                departure_time=departure_time
            )
        else:
            # Legacy routing (using old DB-based system)
            from app.services.routing_service import get_routing_service
            routing_service = get_routing_service(db)
            result = routing_service.find_optimal_route(
                origin=request.origin,
                destination=request.destination,
                departure_time=departure_time
            )
        
        # Handle routing failure
        if not result.get("success"):
            logger.warning("Route not found", extra={
                "origin": origin_str,
                "destination": dest_str,
                "reason": result.get("reason"),
                "error": result.get("error")
            })
            
            return RouteResponse(
                success=False,
                route=None,
                origin=origin_str,
                destination=dest_str,
                mode=request.mode or "optimal",
                generated_at=datetime.now(),
                reason=result.get("reason", "routing_error"),
                explanation=result.get("error", "Route calculation failed"),
                routing_engine=settings.ROUTING_ENGINE
            )
        
        # Build successful response
        route_geometry = [
            RouteGeometryItem(
                segment_id=seg["segment_id"],
                road_name=seg["road_name"],
                coords=seg["coords"],
                traffic_level=seg.get("traffic_level", "medium"),
                predicted_speed=seg.get("predicted_speed"),
                congestion_probability=seg.get("congestion_probability"),
                distance_m=seg.get("distance_m"),
                duration_s=seg.get("duration_s")
            )
            for seg in result.get("route_geometry", [])
        ]
        
        route_segments = [
            RouteSegment(
                segment_id=seg["segment_id"],
                name=seg["name"],
                distance_km=seg["distance_km"],
                max_speed=seg.get("max_speed", 40),
                has_incident=seg.get("has_incident", False),
                incidents=seg.get("incidents", [])
            )
            for seg in result.get("segments", [])
        ]
        
        route_info = RouteInfo(
            segments=route_segments,
            total_distance=result.get("total_distance_km", 0),
            total_duration=result.get("estimated_time_min", 0),
            traffic_conditions="ML-predicted" if result.get("prediction_based") else "estimated",
            route_geometry=route_geometry
        )
        
        logger.info("Route found", extra={
            "origin": origin_str,
            "destination": dest_str,
            "segments": len(route_segments),
            "distance_km": result.get("total_distance_km"),
            "duration_min": result.get("estimated_time_min"),
            "engine": settings.ROUTING_ENGINE
        })
        
        return RouteResponse(
            success=True,
            route=route_info,
            origin=origin_str,
            destination=dest_str,
            mode=request.mode or "optimal",
            departure_time=result.get("departure_time"),
            estimated_arrival_time=result.get("estimated_arrival_time"),
            generated_at=datetime.now(),
            incidents_avoided=0,
            prediction_based=result.get("prediction_based", True),
            explanation=result.get("explanation", "Route calculated successfully"),
            routing_engine=settings.ROUTING_ENGINE
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error in find_optimal_route: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/alternative-routes")
async def find_alternative_routes(
    request: AlternativeRoutesRequest,
    db: Session = Depends(get_db)
):
    """
    Find multiple alternative routes.
    
    Note: Currently returns single optimal route.
    TODO: Implement k-shortest paths or penalty-based alternatives.
    """
    try:
        # For now, just return the optimal route
        route_request = RouteRequest(
            origin=request.origin,
            destination=request.destination,
            departure_time=request.departure_time,
            mode="optimal"
        )
        
        result = await find_optimal_route(route_request, db)
        
        if result.success:
            return {"success": True, "routes": [result], "count": 1}
        else:
            return {"success": False, "routes": [], "count": 0, "reason": result.reason}
            
    except Exception as e:
        logger.error(f"Error finding alternative routes: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/road-status/{road_segment_id}", response_model=RoadStatusResponse)
async def get_road_status(
    road_segment_id: str,
    db: Session = Depends(get_db)
):
    """
    Get status of a specific road segment.
    """
    try:
        segment = db.query(RoadSegment).filter(RoadSegment.id == road_segment_id).first()
        
        if not segment:
            raise HTTPException(status_code=404, detail=f"Road segment '{road_segment_id}' not found")
        
        return RoadStatusResponse(
            success=True,
            road_segment_id=road_segment_id,
            status=segment.status or "open",
            traffic_level="moderate",
            has_accident=False,
            has_construction=False,
            speed_limit=float(segment.maximumAllowedSpeed) if segment.maximumAllowedSpeed else 50,
            current_speed=40,
            timestamp=datetime.now()
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting road status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/graph-stats")
async def get_graph_stats():
    """
    Get statistics about the OSM routing graph.
    Useful for debugging and monitoring.
    """
    from app.services.osm_graph_builder import is_graph_initialized, get_osm_graph
    
    if not is_graph_initialized():
        return {
            "success": False,
            "error": "OSM graph not initialized",
            "routing_engine": settings.ROUTING_ENGINE
        }
    
    try:
        graph = get_osm_graph()
        
        # Count connected nodes
        connected_nodes = set(graph.adjacency.keys())
        for edges in graph.adjacency.values():
            for edge in edges:
                connected_nodes.add(edge.to_node)
        
        # Sample road names
        road_names = set()
        for edges in graph.adjacency.values():
            for edge in edges[:10]:  # Limit sampling
                if edge.name:
                    road_names.add(edge.name)
        
        return {
            "success": True,
            "routing_engine": settings.ROUTING_ENGINE,
            "graph": {
                "total_nodes": len(graph.nodes),
                "connected_nodes": len(connected_nodes),
                "total_edges": graph.edge_count,
                "indexed_nodes": len(graph.node_ids)
            },
            "sample_roads": list(road_names)[:20]
        }
    except Exception as e:
        logger.error(f"Error getting graph stats: {e}")
        return {"success": False, "error": str(e)}
