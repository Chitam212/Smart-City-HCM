"""
Routing Schemas
Pydantic models for routing API requests/responses
"""

from pydantic import BaseModel, Field, model_validator
from typing import List, Optional, Dict, Any, Union
from datetime import datetime


class RouteGeometryItem(BaseModel):
    """Route geometry item ready for Leaflet (coords in [lat, lon] order)"""
    segment_id: str = Field(..., description="Road segment ID")
    road_name: str = Field(..., description="Road name")
    coords: List[List[float]] = Field(..., description="Coordinates in Leaflet order [[lat, lon], ...]")
    predicted_speed: Optional[float] = Field(None, description="AI-predicted speed in km/h")
    congestion_probability: Optional[float] = Field(None, description="Congestion probability 0-1")
    traffic_level: str = Field("medium", description="Traffic level: low, medium, high, severe")
    distance_m: Optional[float] = Field(None, description="Segment distance in meters")
    duration_s: Optional[float] = Field(None, description="Segment duration in seconds")


class RouteSegment(BaseModel):
    """Individual segment in a route"""
    segment_id: str = Field(..., description="Road segment ID")
    name: str = Field(..., description="Road name")
    distance_km: float = Field(..., description="Distance in kilometers")
    max_speed: float = Field(..., description="Maximum allowed speed")
    has_incident: bool = Field(False, description="Has active incident")
    incidents: List[Dict[str, Any]] = Field(default_factory=list, description="Active incidents")
    start_coordinates: Optional[List[float]] = Field(None, description="Start point [lon, lat]")
    end_coordinates: Optional[List[float]] = Field(None, description="End point [lon, lat]")
    line_coordinates: Optional[List[List[float]]] = Field(None, description="Full LineString path [[lon, lat], ...]")


class RouteInfo(BaseModel):
    """Route information"""
    segments: List[RouteSegment] = Field(..., description="Route segments")
    total_distance: float = Field(..., description="Total distance in km")
    total_duration: float = Field(..., description="Total duration in minutes")
    traffic_conditions: str = Field(..., description="Overall traffic conditions")
    route_geometry: Optional[List[RouteGeometryItem]] = Field(None, description="Route geometry ready for Leaflet [[lat, lon], ...]")


class CoordinateInput(BaseModel):
    """Coordinate input with lat/lon"""
    lat: float = Field(..., description="Latitude")
    lon: float = Field(..., description="Longitude")


class RouteRequest(BaseModel):
    """
    Request schema for route finding.
    
    Supports two input modes:
    1. Segment IDs (legacy): origin="segment_001", destination="segment_002"
    2. Coordinates (preferred): origin_lat/lon, destination_lat/lon
    """
    # Legacy segment ID inputs
    origin: Optional[str] = Field(None, description="Origin segment ID (legacy)", example="demo_benthanhmarket")
    destination: Optional[str] = Field(None, description="Destination segment ID (legacy)", example="demo_bitexco")
    
    # Coordinate inputs (preferred for A*-OSM)
    origin_lat: Optional[float] = Field(None, description="Origin latitude")
    origin_lon: Optional[float] = Field(None, description="Origin longitude")
    destination_lat: Optional[float] = Field(None, description="Destination latitude")
    destination_lon: Optional[float] = Field(None, description="Destination longitude")
    
    departure_time: Optional[datetime] = Field(None, description="Departure time (default: now)")
    mode: Optional[str] = Field("optimal", description="Route mode: optimal, fastest, shortest")
    
    @model_validator(mode='after')
    def validate_inputs(self):
        """Validate that either segment IDs or coordinates are provided."""
        has_segment_ids = self.origin is not None and self.destination is not None
        has_coords = all([
            self.origin_lat is not None,
            self.origin_lon is not None,
            self.destination_lat is not None,
            self.destination_lon is not None
        ])
        
        if not has_segment_ids and not has_coords:
            raise ValueError(
                "Must provide either (origin, destination) segment IDs or "
                "(origin_lat, origin_lon, destination_lat, destination_lon) coordinates"
            )
        
        return self


class RouteResponse(BaseModel):
    """Response schema for route finding"""
    success: bool = Field(True, description="Request success status")
    route: Optional[RouteInfo] = Field(None, description="Route information (null if no route found)")
    origin: str = Field(..., description="Origin (segment ID or 'lat,lon')")
    destination: str = Field(..., description="Destination (segment ID or 'lat,lon')")
    mode: str = Field(..., description="Route mode used")
    departure_time: Optional[str] = Field(None, description="Departure time in ISO format")
    estimated_arrival_time: Optional[str] = Field(None, description="Estimated arrival time in ISO format")
    generated_at: datetime = Field(..., description="Response generation time")
    incidents_avoided: Optional[int] = Field(0, description="Number of incidents avoided")
    prediction_based: Optional[bool] = Field(True, description="Whether route uses ML predictions")
    explanation: Optional[str] = Field(None, description="Explanation of routing decision")
    reason: Optional[str] = Field(None, description="Reason if route not found (e.g., 'no_path', 'snap_failed', 'graph_disconnected')")
    routing_engine: Optional[str] = Field(None, description="Routing engine used: 'A_STAR_OSM' or 'LEGACY'")


class AlternativeRoutesRequest(BaseModel):
    """Request for alternative routes"""
    origin: str = Field(..., description="Origin segment ID")
    destination: str = Field(..., description="Destination segment ID")
    departure_time: Optional[datetime] = Field(None, description="Departure time")
    num_alternatives: Optional[int] = Field(3, ge=1, le=5, description="Number of alternative routes (1-5)")


class RoadStatusResponse(BaseModel):
    """Response for road status"""
    success: bool = Field(True, description="Request success status")
    road_segment_id: str = Field(..., description="Road segment ID")
    status: str = Field(..., description="Road status: open, closed, restricted")
    traffic_level: str = Field(..., description="Traffic level: light, moderate, heavy")
    has_accident: bool = Field(False, description="Has active accident")
    has_construction: bool = Field(False, description="Has active construction")
    speed_limit: float = Field(..., description="Speed limit in km/h")
    current_speed: float = Field(..., description="Current average speed")
    timestamp: datetime = Field(..., description="Status timestamp")
