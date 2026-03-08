"""
A* Routing Engine for OSM Graph
Time-based cost with ML speed predictions.

Phase 2 & 3: A* with ML-based edge costs
"""

import heapq
import math
from typing import Dict, List, Tuple, Optional, Set
from datetime import datetime, timedelta
from dataclasses import dataclass

from app.core.logging import get_logger
from app.services.osm_graph_builder import (
    RoadGraph, OSMEdge, OSMNode,
    get_osm_graph, get_spatial_index,
    haversine_distance, DEFAULT_SPEEDS
)

logger = get_logger(__name__)


# =============================================================================
# Route Result Data Structures
# =============================================================================

@dataclass
class RouteSegment:
    """A segment of the route for frontend display."""
    segment_id: str  # e.g., "osm_way_12345_0"
    road_name: str
    coords: List[List[float]]  # [[lat, lon], ...] - Leaflet order
    traffic_level: str  # 'low', 'medium', 'high', 'severe'
    predicted_speed: float  # km/h
    distance_m: float
    duration_s: float


@dataclass
class RouteResult:
    """Complete routing result."""
    success: bool
    segments: List[RouteSegment]
    total_distance_m: float
    total_duration_s: float
    start_node_id: int
    end_node_id: int
    path_node_ids: List[int]
    error: Optional[str] = None
    snap_distance_start_m: float = 0
    snap_distance_end_m: float = 0


# =============================================================================
# ML Speed Predictor Interface
# =============================================================================

class EdgeSpeedPredictor:
    """
    Predicts travel speed for OSM edges using ML models.
    Falls back to road-type defaults when ML unavailable.
    """
    
    def __init__(self):
        self._ml_service = None
        self._feature_service = None
        self._ml_available = False
        self._prediction_cache: Dict[str, Tuple[float, str]] = {}  # edge_key -> (speed, level)
        
        self._init_ml_services()
    
    def _init_ml_services(self):
        """Try to initialize ML services."""
        try:
            from app.services.traffic_prediction_service import TrafficPredictionService
            from app.services.feature_engineering_service import FeatureEngineeringService
            
            self._ml_service = TrafficPredictionService()
            self._ml_available = self._ml_service.is_ready()
            
            if self._ml_available:
                logger.info("ML speed prediction available")
            else:
                logger.info("ML models not ready, using road-type defaults")
                
        except Exception as e:
            logger.warning(f"ML services unavailable: {e}")
            self._ml_available = False
    
    def predict_edge_speed(
        self,
        edge: OSMEdge,
        arrival_time: datetime
    ) -> Tuple[float, str]:
        """
        Predict travel speed and traffic level for an edge.
        
        Returns:
            (predicted_speed_kmh, traffic_level)
        """
        # Check cache first
        cache_key = f"{edge.way_id}_{edge.from_node}_{edge.to_node}"
        if cache_key in self._prediction_cache:
            return self._prediction_cache[cache_key]
        
        # Try ML prediction
        if self._ml_available:
            try:
                speed, level = self._ml_predict(edge, arrival_time)
                self._prediction_cache[cache_key] = (speed, level)
                return speed, level
            except Exception as e:
                logger.debug(f"ML prediction failed for edge, using fallback: {e}")
        
        # Fallback: use road-type default speed
        speed, level = self._fallback_predict(edge, arrival_time)
        self._prediction_cache[cache_key] = (speed, level)
        return speed, level
    
    def _ml_predict(self, edge: OSMEdge, arrival_time: datetime) -> Tuple[float, str]:
        """
        Use ML model to predict speed.
        
        Note: Current ML models are trained on DB segments, not OSM edges.
        We create synthetic features based on:
        - Time of day
        - Day of week  
        - Road type → approximated base speed
        """
        if not self._ml_service or not self._ml_service.is_ready():
            raise RuntimeError("ML not available")
        
        # Create features for prediction
        hour = arrival_time.hour
        day_of_week = arrival_time.weekday()
        
        # Map highway type to approximate "road class" for ML
        highway_type = edge.highway_type
        base_speed = edge.max_speed_kmh
        
        # Synthetic features matching what the model expects
        features = {
            'hour': hour,
            'day_of_week': day_of_week,
            'is_weekend': 1 if day_of_week >= 5 else 0,
            'is_rush_hour': 1 if hour in [7, 8, 9, 17, 18, 19] else 0,
            'base_speed': base_speed,
            'road_class_encoded': self._encode_road_class(highway_type),
            'lane_count': self._estimate_lanes(highway_type),
        }
        
        # Get prediction from ML service
        prediction = self._ml_service.predict(features, model_type='ensemble')
        
        predicted_speed = float(prediction.get('predicted_speed', base_speed))
        congestion_prob = float(prediction.get('congestion_probability', 0.3))
        
        # Clamp speed to reasonable range
        predicted_speed = max(5.0, min(predicted_speed, base_speed * 1.1))
        
        # Determine traffic level
        traffic_level = self._prob_to_level(congestion_prob)
        
        return predicted_speed, traffic_level
    
    def _fallback_predict(self, edge: OSMEdge, arrival_time: datetime) -> Tuple[float, str]:
        """
        Fallback prediction using road type and time-of-day heuristics.
        """
        base_speed = edge.max_speed_kmh
        hour = arrival_time.hour
        day_of_week = arrival_time.weekday()
        
        # Apply time-of-day factor
        if day_of_week < 5:  # Weekday
            if hour in [7, 8, 9]:  # Morning rush
                factor = 0.5
                level = 'high'
            elif hour in [17, 18, 19]:  # Evening rush
                factor = 0.45
                level = 'high'
            elif hour in [11, 12, 13]:  # Lunch hour
                factor = 0.7
                level = 'medium'
            elif hour >= 22 or hour < 6:  # Night
                factor = 0.95
                level = 'low'
            else:
                factor = 0.75
                level = 'medium'
        else:  # Weekend
            if hour >= 10 and hour <= 20:
                factor = 0.7
                level = 'medium'
            else:
                factor = 0.9
                level = 'low'
        
        # Adjust by road type (primary roads more congested)
        if edge.highway_type in ['primary', 'secondary']:
            factor *= 0.9
        elif edge.highway_type in ['residential', 'living_street']:
            factor *= 1.05  # Less traffic on residential
        
        predicted_speed = base_speed * factor
        predicted_speed = max(5.0, predicted_speed)
        
        return predicted_speed, level
    
    def _encode_road_class(self, highway_type: str) -> int:
        """Encode highway type as numeric feature."""
        encoding = {
            'motorway': 1, 'motorway_link': 2,
            'trunk': 3, 'trunk_link': 4,
            'primary': 5, 'primary_link': 6,
            'secondary': 7, 'secondary_link': 8,
            'tertiary': 9, 'tertiary_link': 10,
            'residential': 11, 'living_street': 12,
            'service': 13, 'unclassified': 14,
        }
        return encoding.get(highway_type, 14)
    
    def _estimate_lanes(self, highway_type: str) -> int:
        """Estimate lane count by road type."""
        lanes = {
            'motorway': 6, 'motorway_link': 2,
            'trunk': 4, 'trunk_link': 2,
            'primary': 4, 'primary_link': 2,
            'secondary': 2, 'secondary_link': 1,
            'tertiary': 2, 'tertiary_link': 1,
            'residential': 2, 'living_street': 1,
            'service': 1, 'unclassified': 2,
        }
        return lanes.get(highway_type, 2)
    
    def _prob_to_level(self, congestion_prob: float) -> str:
        """Convert congestion probability to traffic level."""
        if congestion_prob < 0.25:
            return 'low'
        elif congestion_prob < 0.5:
            return 'medium'
        elif congestion_prob < 0.75:
            return 'high'
        else:
            return 'severe'
    
    def clear_cache(self):
        """Clear prediction cache (call at start of each routing request)."""
        self._prediction_cache.clear()


# =============================================================================
# A* Router
# =============================================================================

class AStarOSMRouter:
    """
    A* pathfinding on OSM road network with ML-based travel time costs.
    """
    
    # Maximum speed for heuristic (must be >= any actual speed)
    V_MAX_KMH = 120.0
    V_MAX_MS = V_MAX_KMH / 3.6  # m/s
    
    # Maximum snap distance (meters)
    MAX_SNAP_DISTANCE_M = 500.0
    
    def __init__(self, graph: Optional[RoadGraph] = None):
        self.graph = graph or get_osm_graph()
        self.spatial_index = get_spatial_index()
        self.speed_predictor = EdgeSpeedPredictor()
    
    def find_route(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        departure_time: Optional[datetime] = None
    ) -> RouteResult:
        """
        Find optimal route from start to end coordinates.
        
        Args:
            start_lat, start_lon: Origin coordinates
            end_lat, end_lon: Destination coordinates
            departure_time: When the journey starts (default: now)
            
        Returns:
            RouteResult with segments, distance, duration, etc.
        """
        if departure_time is None:
            departure_time = datetime.now()
        
        # Clear prediction cache for fresh results
        self.speed_predictor.clear_cache()
        
        # Step 1: Snap coordinates to graph nodes
        try:
            start_node_id, start_snap_dist = self.spatial_index.find_nearest_node(start_lat, start_lon)
            end_node_id, end_snap_dist = self.spatial_index.find_nearest_node(end_lat, end_lon)
        except Exception as e:
            return RouteResult(
                success=False,
                segments=[],
                total_distance_m=0,
                total_duration_s=0,
                start_node_id=0,
                end_node_id=0,
                path_node_ids=[],
                error=f"snap_failed: {str(e)}"
            )
        
        # Check snap distance
        if start_snap_dist > self.MAX_SNAP_DISTANCE_M:
            return RouteResult(
                success=False,
                segments=[],
                total_distance_m=0,
                total_duration_s=0,
                start_node_id=start_node_id,
                end_node_id=end_node_id,
                path_node_ids=[],
                error=f"snap_failed: start point too far from road network ({start_snap_dist:.0f}m)"
            )
        
        if end_snap_dist > self.MAX_SNAP_DISTANCE_M:
            return RouteResult(
                success=False,
                segments=[],
                total_distance_m=0,
                total_duration_s=0,
                start_node_id=start_node_id,
                end_node_id=end_node_id,
                path_node_ids=[],
                error=f"snap_failed: end point too far from road network ({end_snap_dist:.0f}m)"
            )
        
        # Check if start and end are the same
        if start_node_id == end_node_id:
            node = self.graph.nodes[start_node_id]
            return RouteResult(
                success=True,
                segments=[],
                total_distance_m=0,
                total_duration_s=0,
                start_node_id=start_node_id,
                end_node_id=end_node_id,
                path_node_ids=[start_node_id],
                snap_distance_start_m=start_snap_dist,
                snap_distance_end_m=end_snap_dist
            )
        
        # Step 2: Run A* algorithm
        logger.info(
            "Starting A* search",
            extra={
                "start_node": start_node_id,
                "end_node": end_node_id,
                "departure_time": departure_time.isoformat()
            }
        )
        
        path, g_scores, cumulative_times = self._astar(
            start_node_id, end_node_id, departure_time
        )
        
        if path is None:
            return RouteResult(
                success=False,
                segments=[],
                total_distance_m=0,
                total_duration_s=0,
                start_node_id=start_node_id,
                end_node_id=end_node_id,
                path_node_ids=[],
                error="graph_disconnected: no path exists between start and end",
                snap_distance_start_m=start_snap_dist,
                snap_distance_end_m=end_snap_dist
            )
        
        # Step 3: Build route segments from path
        segments, total_distance, total_duration = self._build_segments(
            path, departure_time, cumulative_times
        )
        
        logger.info(
            "A* route found",
            extra={
                "path_nodes": len(path),
                "segments": len(segments),
                "distance_m": round(total_distance, 1),
                "duration_s": round(total_duration, 1)
            }
        )
        
        return RouteResult(
            success=True,
            segments=segments,
            total_distance_m=total_distance,
            total_duration_s=total_duration,
            start_node_id=start_node_id,
            end_node_id=end_node_id,
            path_node_ids=path,
            snap_distance_start_m=start_snap_dist,
            snap_distance_end_m=end_snap_dist
        )
    
    def _astar(
        self,
        start_id: int,
        goal_id: int,
        departure_time: datetime
    ) -> Tuple[Optional[List[int]], Dict[int, float], Dict[int, float]]:
        """
        A* algorithm with time-based cost.
        
        Returns:
            (path, g_scores, cumulative_times) or (None, {}, {}) if no path
        """
        goal_node = self.graph.nodes[goal_id]
        
        # Priority queue: (f_score, g_score, node_id)
        open_set = [(0.0, 0.0, start_id)]
        
        # Track best paths
        came_from: Dict[int, Tuple[int, OSMEdge]] = {}  # node -> (prev_node, edge_used)
        g_score: Dict[int, float] = {start_id: 0.0}  # Cost in seconds
        cumulative_time: Dict[int, float] = {start_id: 0.0}  # Time in seconds
        
        closed_set: Set[int] = set()
        
        iterations = 0
        max_iterations = 100000  # Safety limit
        
        while open_set and iterations < max_iterations:
            iterations += 1
            
            # Get node with lowest f_score
            f, g, current = heapq.heappop(open_set)
            
            # Goal reached
            if current == goal_id:
                path = self._reconstruct_path(came_from, current)
                return path, g_score, cumulative_time
            
            # Skip if already processed
            if current in closed_set:
                continue
            closed_set.add(current)
            
            # Get edges from current node
            edges = self.graph.adjacency.get(current, [])
            
            for edge in edges:
                neighbor = edge.to_node
                
                if neighbor in closed_set:
                    continue
                
                # Calculate arrival time at neighbor
                current_time_s = cumulative_time.get(current, 0)
                arrival_time = departure_time + timedelta(seconds=current_time_s)
                
                # Get predicted speed for this edge
                predicted_speed_kmh, _ = self.speed_predictor.predict_edge_speed(edge, arrival_time)
                predicted_speed_ms = predicted_speed_kmh / 3.6
                
                # Cost = travel time in seconds
                edge_cost_s = edge.length_m / predicted_speed_ms
                
                tentative_g = g_score[current] + edge_cost_s
                
                # If this path is better
                if neighbor not in g_score or tentative_g < g_score[neighbor]:
                    came_from[neighbor] = (current, edge)
                    g_score[neighbor] = tentative_g
                    cumulative_time[neighbor] = current_time_s + edge_cost_s
                    
                    # Heuristic: straight-line distance / max speed
                    neighbor_node = self.graph.nodes[neighbor]
                    h = self._heuristic(neighbor_node, goal_node)
                    
                    f_score = tentative_g + h
                    heapq.heappush(open_set, (f_score, tentative_g, neighbor))
        
        # No path found
        logger.warning(
            "A* found no path",
            extra={"start": start_id, "goal": goal_id, "iterations": iterations}
        )
        return None, {}, {}
    
    def _heuristic(self, node: OSMNode, goal: OSMNode) -> float:
        """
        Admissible heuristic: straight-line distance / max possible speed.
        Returns estimated time in seconds.
        """
        dist_m = haversine_distance(node.lat, node.lon, goal.lat, goal.lon)
        return dist_m / self.V_MAX_MS
    
    def _reconstruct_path(
        self,
        came_from: Dict[int, Tuple[int, OSMEdge]],
        current: int
    ) -> List[int]:
        """Reconstruct path from came_from map."""
        path = [current]
        while current in came_from:
            current, _ = came_from[current]
            path.append(current)
        path.reverse()
        return path
    
    def _build_segments(
        self,
        path: List[int],
        departure_time: datetime,
        cumulative_times: Dict[int, float]
    ) -> Tuple[List[RouteSegment], float, float]:
        """
        Build route segments from node path.
        Groups consecutive edges by way_id for cleaner output.
        """
        if len(path) < 2:
            return [], 0.0, 0.0
        
        segments = []
        total_distance = 0.0
        total_duration = 0.0
        
        # Group edges by way_id
        current_way_id = None
        current_coords = []
        current_distance = 0.0
        current_duration = 0.0
        current_name = ""
        current_highway = ""
        current_speeds = []
        current_levels = []
        
        for i in range(len(path) - 1):
            from_id = path[i]
            to_id = path[i + 1]
            
            # Find the edge
            edge = None
            for e in self.graph.adjacency.get(from_id, []):
                if e.to_node == to_id:
                    edge = e
                    break
            
            if edge is None:
                continue
            
            # Get speed prediction
            arrival_time_s = cumulative_times.get(from_id, 0)
            arrival_time = departure_time + timedelta(seconds=arrival_time_s)
            speed_kmh, traffic_level = self.speed_predictor.predict_edge_speed(edge, arrival_time)
            
            # Calculate edge duration
            speed_ms = speed_kmh / 3.6
            edge_duration = edge.length_m / speed_ms
            
            # Check if we should start a new segment
            if current_way_id is None or edge.way_id != current_way_id:
                # Save previous segment if exists
                if current_coords:
                    segment = self._finalize_segment(
                        current_way_id, current_name, current_highway,
                        current_coords, current_distance, current_duration,
                        current_speeds, current_levels, len(segments)
                    )
                    segments.append(segment)
                
                # Start new segment
                current_way_id = edge.way_id
                current_name = edge.name
                current_highway = edge.highway_type
                from_node = self.graph.nodes[from_id]
                current_coords = [[from_node.lat, from_node.lon]]
                current_distance = 0.0
                current_duration = 0.0
                current_speeds = []
                current_levels = []
            
            # Add to current segment
            to_node = self.graph.nodes[to_id]
            current_coords.append([to_node.lat, to_node.lon])
            current_distance += edge.length_m
            current_duration += edge_duration
            current_speeds.append(speed_kmh)
            current_levels.append(traffic_level)
            
            total_distance += edge.length_m
            total_duration += edge_duration
        
        # Finalize last segment
        if current_coords:
            segment = self._finalize_segment(
                current_way_id, current_name, current_highway,
                current_coords, current_distance, current_duration,
                current_speeds, current_levels, len(segments)
            )
            segments.append(segment)
        
        return segments, total_distance, total_duration
    
    def _finalize_segment(
        self,
        way_id: int,
        name: str,
        highway: str,
        coords: List[List[float]],
        distance_m: float,
        duration_s: float,
        speeds: List[float],
        levels: List[str]
    , idx: int) -> RouteSegment:
        """Create a RouteSegment from accumulated edge data."""
        # Average speed
        avg_speed = sum(speeds) / len(speeds) if speeds else 30.0
        
        # Majority traffic level
        level_counts = {}
        for level in levels:
            level_counts[level] = level_counts.get(level, 0) + 1
        traffic_level = max(level_counts, key=level_counts.get) if level_counts else 'medium'
        
        return RouteSegment(
            segment_id=f"osm_way_{way_id}_{idx}",
            road_name=name,
            coords=coords,
            traffic_level=traffic_level,
            predicted_speed=round(avg_speed, 1),
            distance_m=round(distance_m, 1),
            duration_s=round(duration_s, 1)
        )


# =============================================================================
# Module-level router instance
# =============================================================================

_router_instance: Optional[AStarOSMRouter] = None


def get_astar_router() -> AStarOSMRouter:
    """Get the singleton A* router instance."""
    global _router_instance
    if _router_instance is None:
        _router_instance = AStarOSMRouter()
    return _router_instance


def init_astar_router(graph: RoadGraph) -> AStarOSMRouter:
    """Initialize the A* router with a specific graph."""
    global _router_instance
    _router_instance = AStarOSMRouter(graph)
    return _router_instance
