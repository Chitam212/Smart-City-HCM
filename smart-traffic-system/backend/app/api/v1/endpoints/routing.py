"""
Smart Routing API Endpoints
Handles intelligent route finding with traffic prediction
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from datetime import datetime
import json
import math
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.logging import get_logger
from app.schemas.routing import (
    RouteRequest,
    RouteResponse,
    AlternativeRoutesRequest,
    RoadStatusResponse
)
from app.services.routing_service import get_routing_service
from app.models.traffic import RoadSegment

router = APIRouter()
logger = get_logger(__name__)


def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate distance between two coordinates using Haversine formula
    Returns distance in kilometers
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


@router.get("/segments")
async def get_all_segments(db: Session = Depends(get_db)):
    """
    Get all available road segments with their names
    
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
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/find-nearest-segment")
async def find_nearest_segment(
    lat: float = Query(..., description="Latitude"),
    lon: float = Query(..., description="Longitude"),
    db: Session = Depends(get_db)
):
    """
    Find nearest road segment to given coordinates
    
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
            # Try to get segment center coordinates
            seg_lat = None
            seg_lon = None
            
            # Try startPoint first
            if segment.startPoint:
                try:
                    start_geojson = json.loads(segment.startPoint)
                    if 'coordinates' in start_geojson:
                        seg_lon, seg_lat = start_geojson['coordinates']  # GeoJSON is [lon, lat]
                except (json.JSONDecodeError, KeyError, ValueError):
                    pass
            
            # Fallback to location if startPoint not available
            if seg_lat is None and segment.location:
                try:
                    location_geojson = json.loads(segment.location)
                    if location_geojson.get('type') == 'LineString' and 'coordinates' in location_geojson:
                        # Use first point of LineString
                        first_point = location_geojson['coordinates'][0]
                        seg_lon, seg_lat = first_point  # GeoJSON is [lon, lat]
                    elif location_geojson.get('type') == 'Point' and 'coordinates' in location_geojson:
                        seg_lon, seg_lat = location_geojson['coordinates']
                except (json.JSONDecodeError, KeyError, ValueError, IndexError):
                    pass
            
            # Calculate distance if we got coordinates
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
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/find-route", response_model=RouteResponse)
async def find_optimal_route(
    request: RouteRequest,
    db: Session = Depends(get_db)
):
    """
    Tìm đường đi tối ưu từ điểm A đến điểm B
    
    Uses A* algorithm with ML-predicted traffic conditions
    
    Parameters:
    - origin: Origin road segment ID
    - destination: Destination road segment ID
    - departure_time: Departure time (optional, default: now)
    
    Returns:
    - Optimal route with segments, distance, estimated time
    - If no route found: success=False, route=null, reason="no_path"
    
    Error Codes:
    - 422: Invalid input (empty origin/destination)
    - 200 with route=null: No path found between valid segments
    """
    # Validate input - return 422 for empty/invalid input
    if not request.origin or not request.origin.strip():
        raise HTTPException(
            status_code=422,
            detail={"message": "Validation error", "field": "origin", "error": "Origin segment ID is required"}
        )
    if not request.destination or not request.destination.strip():
        raise HTTPException(
            status_code=422,
            detail={"message": "Validation error", "field": "destination", "error": "Destination segment ID is required"}
        )
    
    try:
        logger.info("Route request received", extra={
            "origin": str(request.origin),
            "destination": str(request.destination),
            "mode": request.mode
        })
        routing_service = get_routing_service(db)
        
        # Find optimal route
        result = routing_service.find_optimal_route(
            origin=request.origin,
            destination=request.destination,
            departure_time=request.departure_time
        )
        
        logger.info("Route calculated", extra={
            "success": result.get('success'),
            "segment_count": len(result.get('segments', [])),
            "total_distance_km": result.get('total_distance_km'),
            "total_duration_min": result.get('total_duration_min')
        })
        for seg in result.get('segments', []):
            logger.debug("Segment traffic prediction", extra={
                "segment_id": seg.get('segment_id'),
                "traffic_level": seg.get('predicted_traffic_level', 'NO LEVEL'),
                "speed_kmh": seg.get('predicted_speed', 'NO SPEED')
            })
        
        # Handle no route found - return 200 with route=null (not 404)
        if not result['success']:
            error_msg = result.get('error', 'Route not found')
            
            # Determine reason code
            if 'not found in road network' in error_msg:
                reason = 'invalid_segment'
            elif 'No route found' in error_msg:
                reason = 'no_path'
            else:
                reason = 'routing_error'
            
            logger.warning("Route not found", extra={
                "origin": request.origin,
                "destination": request.destination,
                "reason": reason,
                "error": error_msg
            })
            
            return {
                "success": False,
                "route": None,
                "origin": request.origin,
                "destination": request.destination,
                "mode": request.mode or "optimal",
                "generated_at": datetime.now(),
                "reason": reason,
                "explanation": error_msg
            }
        
        # Parse GeoJSON coordinates from database and get traffic predictions
        from app.models.traffic import RoadSegment
        from app.services.traffic_prediction_service import TrafficPredictionService
        from app.services.feature_engineering_service import FeatureEngineeringService
        
        prediction_service = TrafficPredictionService()
        feature_service = FeatureEngineeringService(db)
        
        # =======================================================================
        # BUILD route_geometry: Leaflet-ready coordinates with direction continuity
        # =======================================================================
        route_geometry = []
        prev_end_coord = None  # Track previous segment's end for continuity check
        
        for idx, segment in enumerate(result['segments']):
            segment_id = segment['segment_id']
            # Fetch segment with coordinates
            db_segment = db.query(RoadSegment).filter(RoadSegment.id == segment_id).first()
            
            # Initialize geometry variables
            geojson_coords = []  # [lon, lat] format from DB
            
            if db_segment:
                try:
                    # Priority 1: Use location (LineString) for full road geometry
                    if db_segment.location:
                        location_geojson = json.loads(db_segment.location)
                        if location_geojson.get('type') == 'LineString' and 'coordinates' in location_geojson:
                            geojson_coords = location_geojson['coordinates']
                            segment['line_coordinates'] = geojson_coords
                    
                    # Priority 2: Fallback to startPoint and endPoint
                    if not geojson_coords:
                        start_coord = None
                        end_coord = None
                        
                        if db_segment.startPoint:
                            start_geojson = json.loads(db_segment.startPoint)
                            if 'coordinates' in start_geojson:
                                start_coord = start_geojson['coordinates']  # [lon, lat]
                                segment['start_coordinates'] = start_coord
                        
                        if db_segment.endPoint:
                            end_geojson = json.loads(db_segment.endPoint)
                            if 'coordinates' in end_geojson:
                                end_coord = end_geojson['coordinates']  # [lon, lat]
                                segment['end_coordinates'] = end_coord
                        
                        if start_coord and end_coord:
                            geojson_coords = [start_coord, end_coord]
                            segment['line_coordinates'] = geojson_coords
                    
                    # 🎨 Get ML prediction for traffic level
                    arrival_time_str = segment.get('arrival_time')
                    if arrival_time_str:
                        arrival_time = datetime.fromisoformat(arrival_time_str)
                        features = feature_service.engineer_features(segment_id, arrival_time)
                        
                        if features and prediction_service.is_ready():
                            prediction = prediction_service.predict(features, model_type='ensemble')
                            congestion_prob = float(prediction.get('congestion_probability', 0.3))
                            
                            # Determine traffic level based on congestion probability
                            if congestion_prob < 0.3:
                                traffic_level = 'low'  # 🟢 Green
                            elif congestion_prob < 0.6:
                                traffic_level = 'medium'  # 🟡 Yellow
                            else:
                                traffic_level = 'high'  # 🔴 Red
                            
                            segment['traffic_level'] = traffic_level
                            segment['congestion_probability'] = round(congestion_prob, 2)
                        else:
                            # Fallback if ML not ready
                            segment['traffic_level'] = 'medium'
                            segment['congestion_probability'] = 0.3
                    else:
                        segment['traffic_level'] = 'medium'
                        segment['congestion_probability'] = 0.3
                        
                except (json.JSONDecodeError, KeyError, TypeError) as e:
                    # If parse fails, skip coordinates
                    logger.warning("Could not parse GeoJSON for segment", extra={
                        "segment_id": segment_id,
                        "error": str(e)
                    })
                    segment['traffic_level'] = 'medium'
                    segment['congestion_probability'] = 0.3
            
            # =======================================================================
            # Convert [lon, lat] → [lat, lon] for Leaflet and check direction continuity
            # =======================================================================
            if geojson_coords and len(geojson_coords) >= 2:
                # Convert GeoJSON [lon, lat] to Leaflet [lat, lon]
                leaflet_coords = [[coord[1], coord[0]] for coord in geojson_coords]
                
                # Check direction continuity with previous segment
                if prev_end_coord is not None:
                    current_start = leaflet_coords[0]
                    current_end = leaflet_coords[-1]
                    
                    # Calculate distance from prev_end to current_start and current_end
                    dist_to_start = calculate_distance(
                        prev_end_coord[0], prev_end_coord[1],
                        current_start[0], current_start[1]
                    )
                    dist_to_end = calculate_distance(
                        prev_end_coord[0], prev_end_coord[1],
                        current_end[0], current_end[1]
                    )
                    
                    # If current_end is closer to prev_end, reverse the coords
                    if dist_to_end < dist_to_start:
                        leaflet_coords = leaflet_coords[::-1]
                        logger.debug("Reversed segment coords for continuity", extra={
                            "segment_id": segment_id,
                            "dist_to_start": round(dist_to_start, 4),
                            "dist_to_end": round(dist_to_end, 4)
                        })
                    
                    # Warn if discontinuity is large (> 200m)
                    min_dist = min(dist_to_start, dist_to_end)
                    if min_dist > 0.2:  # 200 meters
                        logger.warning("Large discontinuity between segments", extra={
                            "prev_segment_idx": idx - 1,
                            "current_segment_id": segment_id,
                            "discontinuity_km": round(min_dist, 4)
                        })
                
                # Update prev_end_coord for next iteration
                prev_end_coord = leaflet_coords[-1]
                
                # Add to route_geometry
                route_geometry.append({
                    "segment_id": segment_id,
                    "road_name": segment.get('name', segment_id),
                    "coords": leaflet_coords,
                    "predicted_speed": segment.get('predicted_speed'),
                    "congestion_probability": segment.get('congestion_probability'),
                    "traffic_level": segment.get('traffic_level', 'medium')
                })
            else:
                logger.warning("Segment has no valid coordinates", extra={
                    "segment_id": segment_id
                })
        
        return {
            "success": True,
            "route": {
                "segments": result['segments'],
                "total_distance": result['total_distance_km'],
                "total_duration": result['estimated_time_min'],
                "traffic_conditions": "ML-predicted",
                "route_geometry": route_geometry
            },
            "origin": request.origin,
            "destination": request.destination,
            "mode": request.mode or "optimal",
            "departure_time": result.get('departure_time'),
            "estimated_arrival_time": result.get('estimated_arrival_time'),
            "generated_at": datetime.now(),
            "incidents_avoided": result.get('incidents_avoided', 0),
            "prediction_based": result.get('prediction_based', True),
            "explanation": result.get('explanation', '')
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error in find_optimal_route", extra={
            "error_type": type(e).__name__,
            "error_message": str(e)
        }, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/alternative-routes", response_model=List[RouteResponse])
async def find_alternative_routes(
    request: AlternativeRoutesRequest,
    db: Session = Depends(get_db)
):
    """
    Tìm nhiều lộ trình thay thế
    
    Parameters:
    - origin: Điểm xuất phát (segment ID)
    - destination: Điểm đích (segment ID)
    - num_alternatives: Số lộ trình thay thế (1-5)
    
    Returns:
    - List of alternative routes sorted by preference
    """
    try:
        routing_service = get_routing_service(db)
        
        # Find alternative routes
        routes = routing_service.find_alternative_routes(
            origin=request.origin,
            destination=request.destination,
            departure_time=request.departure_time,
            num_routes=min(request.num_alternatives or 3, 5)
        )
        
        # Format response
        results = []
        for i, route in enumerate(routes):
            if route['success']:
                results.append({
                    "success": True,
                    "route": {
                        "segments": route['segments'],
                        "total_distance": route['total_distance_km'],
                        "total_duration": route['estimated_time_min'],
                        "traffic_conditions": f"Alternative {i+1}"
                    },
                    "origin": request.origin,
                    "destination": request.destination,
                    "mode": "alternative",
                    "generated_at": datetime.now()
                })
        
        return results
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/road-status/{road_segment_id}", response_model=RoadStatusResponse)
async def get_road_status(
    road_segment_id: str,
    db: Session = Depends(get_db)
):
    """
    Kiểm tra trạng thái đoạn đường
    
    Parameters:
    - road_segment_id: ID đoạn đường
    
    Returns:
    - Road status including traffic, accidents, construction
    """
    try:
        # TODO: Query road status
        return {
            "success": True,
            "road_segment_id": road_segment_id,
            "status": "open",
            "traffic_level": "moderate",
            "has_accident": False,
            "has_construction": False,
            "speed_limit": 50,
            "current_speed": 42,
            "timestamp": datetime.now()
        }
    except Exception as e:
        raise HTTPException(status_code=404, detail="Road segment not found")


@router.post("/reroute")
async def reroute(
    current_route_id: str,
    current_location: dict,
    db: Session = Depends(get_db)
):
    """
    Tính toán lại lộ trình khi có thay đổi
    
    Parameters:
    - current_route_id: ID lộ trình hiện tại
    - current_location: Vị trí hiện tại
    
    Returns:
    - Updated route from current location
    """
    try:
        # TODO: Implement rerouting
        return {
            "success": True,
            "message": "Route updated successfully",
            "new_route": {},
            "reason": "Traffic conditions changed"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
