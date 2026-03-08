"""
Smart Routing Service
A* algorithm with ML-predicted traffic weights and incident avoidance
"""

import heapq
import math
import json
from typing import Dict, List, Tuple, Optional, Set
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)

from app.services.traffic_prediction_service import TrafficPredictionService
from app.services.feature_engineering_service import FeatureEngineeringService
from app.models.traffic import RoadSegment
from app.models.road_accident import RoadAccident
from app.models.city_work import CityWork


class RoadGraph:
    """
    Represents the road network as a directed graph
    """
    
    def __init__(self):
        self.adjacency_list: Dict[str, List[Tuple[str, float]]] = {}
        self.segment_info: Dict[str, Dict] = {}
    
    def add_segment(self, segment_id: str, info: Dict):
        """Add a road segment to the graph"""
        if segment_id not in self.adjacency_list:
            self.adjacency_list[segment_id] = []
        self.segment_info[segment_id] = info
    
    def add_connection(self, from_segment: str, to_segment: str, distance: float):
        """Add a directed edge between segments"""
        if from_segment not in self.adjacency_list:
            self.adjacency_list[from_segment] = []
        
        # Check if connection already exists
        existing = [conn for conn in self.adjacency_list[from_segment] if conn[0] == to_segment]
        if not existing:
            self.adjacency_list[from_segment].append((to_segment, distance))
    
    def get_neighbors(self, segment_id: str) -> List[Tuple[str, float]]:
        """Get all neighboring segments and their distances"""
        return self.adjacency_list.get(segment_id, [])
    
    def get_all_segments(self) -> List[str]:
        """Get all segment IDs in the graph"""
        return list(self.adjacency_list.keys())


class SmartRoutingService:
    """
    Intelligent routing service using A* algorithm with ML predictions
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.prediction_service = TrafficPredictionService()
        self.feature_service = FeatureEngineeringService(db)
        self.graph = self._build_graph()
    
    def _build_graph(self) -> RoadGraph:
        """
        Build road network graph from database
        
        Creates connections based on:
        1. Road segments in database
        2. Geographic proximity (end point close to start point) - PRIMARY METHOD
        3. Manual connection definitions for demo_* segments
        """
        graph = RoadGraph()
        
        # Get all road segments from database
        segments = self.db.query(RoadSegment).all()
        segment_map = {seg.id: seg for seg in segments}
        
        # Parse GeoJSON coordinates for each segment
        segment_coords = {}  # {segment_id: {'start': [lat, lon], 'end': [lat, lon]}}
        
        for segment in segments:
            info = {
                'id': segment.id,
                'name': segment.roadName or segment.name or f"Segment {segment.id}",
                'start_lat': None,
                'start_lon': None,
                'end_lat': None,
                'end_lon': None,
                'total_lanes': segment.totalLaneNumber or 2,
                'max_speed': float(segment.maximumAllowedSpeed) if segment.maximumAllowedSpeed else 40.0,
                'road_class': segment.roadClass or 'Secondary'
            }
            
            # Parse startPoint and endPoint GeoJSON
            try:
                if segment.startPoint:
                    start_geojson = json.loads(segment.startPoint)
                    if 'coordinates' in start_geojson:
                        # GeoJSON: [lon, lat]
                        info['start_lon'] = start_geojson['coordinates'][0]
                        info['start_lat'] = start_geojson['coordinates'][1]
                
                if segment.endPoint:
                    end_geojson = json.loads(segment.endPoint)
                    if 'coordinates' in end_geojson:
                        info['end_lon'] = end_geojson['coordinates'][0]
                        info['end_lat'] = end_geojson['coordinates'][1]
                
                # Store for proximity check
                if info['start_lat'] and info['end_lat']:
                    segment_coords[segment.id] = {
                        'start': [info['start_lat'], info['start_lon']],
                        'end': [info['end_lat'], info['end_lon']],
                        'length': float(segment.length) / 1000.0 if segment.length else 0.5
                    }
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                logger.debug(f"Could not parse coords for {segment.id}: {e}")
            
            graph.add_segment(segment.id, info)
        
        # Separate segments by prefix
        demo_segments = [seg for seg in segments if seg.id.startswith('demo_')]
        osm_segments = [seg for seg in segments if seg.id.startswith('seg_')]
        regular_segments = [seg for seg in segments if seg.id.startswith('segment_')]
        
        edge_count = 0
        
        # =====================================================================
        # 1. BUILD PROXIMITY-BASED CONNECTIONS FOR OSM SEGMENTS (seg_*)
        # =====================================================================
        PROXIMITY_THRESHOLD_KM = 0.05  # 50 meters - endpoints within 50m are connected
        
        if osm_segments:
            osm_ids = [seg.id for seg in osm_segments if seg.id in segment_coords]
            logger.info(f"Building proximity graph for {len(osm_ids)} OSM segments")
            
            for i, seg1_id in enumerate(osm_ids):
                coords1 = segment_coords[seg1_id]
                
                for seg2_id in osm_ids:
                    if seg1_id == seg2_id:
                        continue
                    
                    coords2 = segment_coords[seg2_id]
                    
                    # Check if seg1's END is close to seg2's START (forward connection)
                    dist_end_to_start = self._calculate_distance(
                        coords1['end'][0], coords1['end'][1],
                        coords2['start'][0], coords2['start'][1]
                    )
                    
                    if dist_end_to_start <= PROXIMITY_THRESHOLD_KM:
                        distance = coords2['length']
                        graph.add_connection(seg1_id, seg2_id, distance)
                        edge_count += 1
                    
                    # Check if seg1's END is close to seg2's END (reverse connection)
                    dist_end_to_end = self._calculate_distance(
                        coords1['end'][0], coords1['end'][1],
                        coords2['end'][0], coords2['end'][1]
                    )
                    
                    if dist_end_to_end <= PROXIMITY_THRESHOLD_KM:
                        distance = coords2['length']
                        graph.add_connection(seg1_id, seg2_id, distance)
                        edge_count += 1
            
            logger.info(f"OSM proximity graph: {edge_count} edges created")
        
        # =====================================================================
        # 2. BUILD DEMO TOPOLOGY (for demo_* segments with parallel routes)
        # =====================================================================
        if len(demo_segments) >= 4:
            demo_connections = [
                ('demo_benthanhmarket', 'demo_nguyenhue', 0.8),
                ('demo_nguyenhue', 'demo_bitexco', 0.7),
                ('demo_benthanhmarket', 'demo_vovantam', 1.2),
                ('demo_vovantam', 'demo_bitexco', 1.3),
                ('demo_bitexco', 'demo_hamnghi', 0.5),
                ('demo_hamnghi', 'demo_nguyenhue', 0.6),
                ('demo_nguyenhue', 'demo_benthanhmarket', 0.8),
                ('demo_bitexco', 'demo_nguyenhue', 0.7),
                ('demo_vovantam', 'demo_benthanhmarket', 1.2),
                ('demo_bitexco', 'demo_vovantam', 1.3),
                ('demo_hamnghi', 'demo_bitexco', 0.5),
                ('demo_nguyenhue', 'demo_hamnghi', 0.6),
            ]
            
            for from_id, to_id, distance_km in demo_connections:
                if from_id in segment_map and to_id in segment_map:
                    graph.add_connection(from_id, to_id, distance_km)
                    edge_count += 1
        
        # =====================================================================
        # 3. BUILD SEQUENTIAL CHAIN FOR segment_* SEGMENTS (fallback)
        # =====================================================================
        if regular_segments:
            regular_ids = sorted([seg.id for seg in regular_segments])
            
            for i in range(len(regular_ids) - 1):
                current_id = regular_ids[i]
                next_id = regular_ids[i + 1]
                
                current_seg = segment_map[current_id]
                distance = float(current_seg.length) / 1000.0 if current_seg.length else 1.5
                
                graph.add_connection(current_id, next_id, distance)
                graph.add_connection(next_id, current_id, distance)
                edge_count += 2
        
        # =====================================================================
        # 4. LOG GRAPH STATISTICS
        # =====================================================================
        total_segments = len(segments)
        logger.info(
            "Road graph built",
            extra={
                "segment_count": total_segments,
                "osm_segment_count": len(osm_segments),
                "demo_segment_count": len(demo_segments),
                "regular_segment_count": len(regular_segments),
                "edge_count": edge_count
            }
        )
        
        return graph
    
    def _is_connected(self, seg1: RoadSegment, seg2: RoadSegment, threshold_km: float = 0.1) -> bool:
        """
        Check if two segments are connected
        (seg1's end point is close to seg2's start point)
        """
        if not all([
            seg1.EndPointLatitude, seg1.EndPointLongitude,
            seg2.StartPointLatitude, seg2.StartPointLongitude
        ]):
            return False
        
        distance = self._calculate_distance(
            seg1.EndPointLatitude, seg1.EndPointLongitude,
            seg2.StartPointLatitude, seg2.StartPointLongitude
        )
        
        return distance <= threshold_km
    
    def _calculate_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """
        Calculate distance between two points using Haversine formula
        Returns distance in kilometers
        """
        R = 6371  # Earth's radius in km
        
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)
        
        a = (math.sin(delta_lat / 2) ** 2 +
             math.cos(lat1_rad) * math.cos(lat2_rad) *
             math.sin(delta_lon / 2) ** 2)
        c = 2 * math.asin(math.sqrt(a))
        
        return R * c
    
    def _get_active_incidents(self) -> Dict[str, List[Dict]]:
        """
        Get active accidents and construction zones
        Returns dict mapping segment_id to list of incidents
        """
        incidents = {}
        
        # Note: RoadAccident table does not have a column that references RoadSegment
        # Skipping accident queries for now - can be added if schema is updated
        
        # Get active construction zones
        try:
            query = text("""
                SELECT 
                    roadImpacted,
                    startDate,
                    endDate,
                    workState
                FROM CityWork
                WHERE workState IN ('open', 'authorized', 'planned')
                AND GETDATE() BETWEEN startDate AND endDate
                AND roadImpacted IS NOT NULL
            """)
            
            result = self.db.execute(query)
            for row in result:
                segment_id = row[0]
                if segment_id not in incidents:
                    incidents[segment_id] = []
                incidents[segment_id].append({
                    'type': 'construction',
                    'start': row[1],
                    'end': row[2],
                    'state': row[3]
                })
        except Exception as e:
            logger.warning("Could not fetch construction zones", extra={"error": str(e)})
        
        return incidents
    
    def _calculate_segment_cost(
        self,
        segment_id: str,
        distance: float,
        arrival_time: datetime,
        incidents: Dict[str, List[Dict]]
    ) -> float:
        """
        Calculate cost (travel time) for a segment
        
        ⭐ KEY FEATURE: Uses PREDICTED traffic at ARRIVAL TIME, not current time!
        This solves the problem: "If traffic jam at point C will clear before I arrive,
        route through C is still optimal!"
        
        NEW FORMULA (Option A - Physics-based):
            cost = (distance / predicted_speed) * 60 + incident_delay_minutes
        
        LEGACY FORMULA (when LEGACY_COST_MODE=True):
            cost = base_time * congestion_factor * incident_penalty
        
        Args:
            segment_id: Road segment ID
            distance: Distance in km
            arrival_time: Expected ARRIVAL time at this segment (not departure!)
            incidents: Active incidents map
            
        Returns:
            Cost in minutes
        """
        segment_info = self.graph.segment_info.get(segment_id)
        if not segment_info:
            return float('inf')
        
        # 🎯 CRITICAL: Get ML prediction for ARRIVAL TIME (when you'll reach this segment)
        # This predicts traffic conditions at the time you'll actually be there!
        features = self.feature_service.engineer_features(segment_id, arrival_time)
        
        if features and self.prediction_service.is_ready():
            # Use ML prediction for FUTURE traffic at arrival time
            prediction = self.prediction_service.predict(features, model_type='ensemble')
            predicted_speed = float(prediction.get('predicted_speed', segment_info['max_speed']))
            congestion_prob = float(prediction.get('congestion_probability', 0.5))
        else:
            # Fallback: use configurable ratio of max speed
            predicted_speed = float(segment_info['max_speed']) * settings.FALLBACK_SPEED_RATIO
            congestion_prob = 0.3
        
        # Ensure minimum speed to avoid division by zero
        predicted_speed = max(predicted_speed, 5.0)
        
        # Base travel time in minutes (using PREDICTED speed at arrival time)
        # Convert distance to float to avoid Decimal/float operation error
        base_time = (float(distance) / predicted_speed) * 60.0
        
        # ========== LEGACY MODE (rollback support) ==========
        if settings.LEGACY_COST_MODE:
            # Old heuristic formula: multiply by congestion factor and incident penalty
            congestion_factor = 1.0 + (congestion_prob * 2.0)
            incident_penalty = 1.0
            if segment_id in incidents:
                for incident in incidents[segment_id]:
                    if incident['type'] == 'accident':
                        severity = incident.get('severity', 1)
                        incident_penalty *= (1.5 + severity * 0.1)
                    elif incident['type'] == 'construction':
                        incident_penalty *= 1.3
            return base_time * congestion_factor * incident_penalty
        
        # ========== NEW PHYSICS-BASED FORMULA (Option A) ==========
        # Cost = travel_time + additive_incident_delay
        # Note: congestion_prob is NOT used in cost calculation (speed already reflects conditions)
        # congestion_prob is kept for display/API purposes only
        
        incident_delay = 0.0
        if segment_id in incidents:
            for incident in incidents[segment_id]:
                if incident['type'] == 'accident':
                    incident_delay += settings.INCIDENT_ACCIDENT_DELAY_MINUTES
                elif incident['type'] == 'construction':
                    incident_delay += settings.INCIDENT_CONSTRUCTION_DELAY_MINUTES
        
        # Final cost: travel time + incident delays
        cost = base_time + incident_delay
        
        return cost
    
    def _heuristic(self, segment_id: str, goal_id: str) -> float:
        """
        A* heuristic function - estimated time to goal
        Returns estimated time in minutes
        
        Uses geographic distance if coordinates available, otherwise falls back
        to segment number-based estimation
        """
        seg1 = self.graph.segment_info.get(segment_id)
        seg2 = self.graph.segment_info.get(goal_id)
        
        if not seg1 or not seg2:
            return 0
        
        # Try to use real coordinates (from OSM data)
        if (seg1.get('end_lat') and seg1.get('end_lon') and 
            seg2.get('start_lat') and seg2.get('start_lon')):
            
            # Calculate straight-line distance to goal
            distance_km = self._calculate_distance(
                seg1['end_lat'], seg1['end_lon'],
                seg2['start_lat'], seg2['start_lon']
            )
            
            # Estimate time at average speed of 30 km/h
            estimated_time = (distance_km / 30.0) * 60.0  # minutes
            return estimated_time
        
        # Fallback: Extract segment numbers (e.g., "segment_001" -> 1)
        try:
            num1 = int(segment_id.split('_')[-1])
            num2 = int(goal_id.split('_')[-1])
            
            # Estimate: each segment is ~0.3 km, average speed 30 km/h
            segment_distance = abs(num2 - num1)
            estimated_km = segment_distance * 0.3
            estimated_time = (estimated_km / 30.0) * 60.0  # minutes
            
            return estimated_time
        except (ValueError, IndexError):
            # Final fallback
            return 0
    
    def find_optimal_route(
        self,
        origin: str,
        destination: str,
        departure_time: Optional[datetime] = None
    ) -> Dict:
        """
        Find optimal route using A* algorithm with ML predictions
        
        Args:
            origin: Origin segment ID
            destination: Destination segment ID
            departure_time: Departure time (default: now)
            
        Returns:
            Route information dict
        """
        if departure_time is None:
            departure_time = datetime.now()
        
        # Check if origin and destination exist
        if origin not in self.graph.adjacency_list:
            return {
                'success': False,
                'error': f'Origin segment {origin} not found in road network'
            }
        
        if destination not in self.graph.adjacency_list:
            return {
                'success': False,
                'error': f'Destination segment {destination} not found in road network'
            }
        
        # Get active incidents
        incidents = self._get_active_incidents()
        
        # A* algorithm
        # Priority queue: (f_cost, g_cost, segment_id)
        open_set = [(0, 0, origin)]
        came_from = {}
        g_score = {origin: 0}
        f_score = {origin: self._heuristic(origin, destination)}
        closed_set: Set[str] = set()
        
        # ⭐ Track cumulative time to calculate arrival time at each segment
        cumulative_time = {origin: 0}  # Minutes from departure
        
        while open_set:
            # Get segment with lowest f_score
            current_f, current_g, current = heapq.heappop(open_set)
            
            # Goal reached
            if current == destination:
                path = self._reconstruct_path(came_from, current)
                return self._format_route_result(
                    path, g_score, departure_time, incidents, cumulative_time
                )
            
            # Skip if already processed
            if current in closed_set:
                continue
            
            closed_set.add(current)
            
            # Explore neighbors
            for neighbor, distance in self.graph.get_neighbors(current):
                if neighbor in closed_set:
                    continue
                
                # Convert distance to float to avoid Decimal arithmetic issues
                distance = float(distance)
                
                # 🎯 CRITICAL: Calculate ARRIVAL TIME at neighbor segment
                # arrival_time = departure_time + time_to_reach_current + time_to_reach_neighbor
                current_cumulative_minutes = float(cumulative_time.get(current, 0))
                estimated_arrival_time = departure_time + timedelta(minutes=current_cumulative_minutes)
                
                # Calculate cost to neighbor using PREDICTED traffic at arrival time
                segment_cost = self._calculate_segment_cost(
                    neighbor, distance, estimated_arrival_time, incidents
                )
                
                tentative_g = g_score[current] + segment_cost
                
                # If this path to neighbor is better
                if neighbor not in g_score or tentative_g < g_score[neighbor]:
                    came_from[neighbor] = current
                    g_score[neighbor] = tentative_g
                    cumulative_time[neighbor] = current_cumulative_minutes + segment_cost
                    f_score[neighbor] = tentative_g + self._heuristic(neighbor, destination)
                    heapq.heappush(open_set, (f_score[neighbor], tentative_g, neighbor))
        
        # No path found
        return {
            'success': False,
            'error': 'No route found between origin and destination'
        }
    
    def _reconstruct_path(self, came_from: Dict[str, str], current: str) -> List[str]:
        """Reconstruct path from came_from map"""
        path = [current]
        while current in came_from:
            current = came_from[current]
            path.append(current)
        path.reverse()
        return path
    
    def _format_route_result(
        self,
        path: List[str],
        g_score: Dict[str, float],
        departure_time: datetime,
        incidents: Dict[str, List[Dict]],
        cumulative_time: Dict[str, float]
    ) -> Dict:
        """Format route result with detailed information"""
        segments_info = []
        total_distance = 0
        
        for i in range(len(path)):
            segment_id = path[i]
            segment = self.graph.segment_info.get(segment_id)
            
            if not segment:
                continue
            
            # Calculate distance to next segment
            distance = 0
            if i < len(path) - 1:
                next_segment = path[i + 1]
                for neighbor, dist in self.graph.get_neighbors(segment_id):
                    if neighbor == next_segment:
                        distance = dist
                        break
            
            total_distance += distance
            
            # Get incidents on this segment
            segment_incidents = incidents.get(segment_id, [])
            
            # ⭐ Calculate arrival time at this segment
            segment_arrival_time = departure_time + timedelta(minutes=float(cumulative_time.get(segment_id, 0)))
            
            # 🎯 Get ML prediction for this segment at arrival time
            features = self.feature_service.engineer_features(segment_id, segment_arrival_time)
            predicted_speed = None
            predicted_traffic_level = None
            
            if features and self.prediction_service.is_ready():
                try:
                    predictions = self.prediction_service.predict(features, model_type='ensemble')
                    predicted_speed = float(predictions.get('predicted_speed', segment['max_speed']))
                    
                    # Determine traffic level based on predicted speed vs max speed
                    speed_ratio = predicted_speed / segment['max_speed'] if segment['max_speed'] > 0 else 1.0
                    if speed_ratio >= 0.8:
                        predicted_traffic_level = 'low'
                    elif speed_ratio >= 0.5:
                        predicted_traffic_level = 'medium'
                    else:
                        predicted_traffic_level = 'high'
                except Exception as e:
                    logger.warning("Prediction failed for segment", extra={"segment_id": segment_id, "error": str(e)})
                    predicted_speed = float(segment['max_speed'])
                    predicted_traffic_level = 'low'
            else:
                # Fallback to max speed if ML not available
                predicted_speed = float(segment['max_speed'])
                predicted_traffic_level = 'low'
            
            # Query full geometry from database
            try:
                db_segment = self.db.query(RoadSegment).filter(RoadSegment.id == segment_id).first()
                line_coordinates = []
                if db_segment and db_segment.location:
                    # location is GeoJSON LineString
                    location_data = json.loads(db_segment.location) if isinstance(db_segment.location, str) else db_segment.location
                    if location_data and 'coordinates' in location_data:
                        line_coordinates = location_data['coordinates']
                
                # Fallback to start/end points if no LineString
                if not line_coordinates and segment.get('start_point') and segment.get('end_point'):
                    line_coordinates = [segment['start_point'], segment['end_point']]
            except Exception as e:
                logger.warning("Could not fetch geometry for segment", extra={"segment_id": segment_id, "error": str(e)})
                # Fallback to start/end points
                line_coordinates = [segment.get('start_point', [0, 0]), segment.get('end_point', [0, 0])]
            
            segments_info.append({
                'segment_id': segment_id,
                'name': segment['name'],
                'distance_km': round(distance, 2),
                'max_speed': segment['max_speed'],
                'predicted_speed': predicted_speed,
                'predicted_traffic_level': predicted_traffic_level,
                'line_coordinates': line_coordinates,
                'arrival_time': segment_arrival_time.isoformat(),
                'has_incident': len(segment_incidents) > 0,
                'incidents': segment_incidents
            })
        
        total_time = float(g_score.get(path[-1], 0))
        estimated_arrival = departure_time + timedelta(minutes=total_time)
        
        return {
            'success': True,
            'path': path,
            'segments': segments_info,
            'total_distance_km': round(total_distance, 2),
            'estimated_time_min': round(total_time, 1),
            'departure_time': departure_time.isoformat(),
            'estimated_arrival_time': estimated_arrival.isoformat(),
            'incidents_avoided': sum(1 for seg in segments_info if seg['has_incident']),
            'prediction_based': True,  # ⭐ Flag indicating this uses predictive routing
            'explanation': 'Route calculated using AI-predicted traffic at arrival times for each segment'
        }
    
    def find_alternative_routes(
        self,
        origin: str,
        destination: str,
        departure_time: Optional[datetime] = None,
        num_routes: int = 3
    ) -> List[Dict]:
        """
        Find multiple alternative routes
        
        Strategy: Remove segments from optimal path and find new routes
        """
        routes = []
        
        # Find first optimal route
        route1 = self.find_optimal_route(origin, destination, departure_time)
        if route1['success']:
            routes.append(route1)
        
        # TODO: Implement k-shortest paths algorithm for true alternatives
        # For now, return just the optimal route
        
        return routes


def get_routing_service(db: Session) -> SmartRoutingService:
    """Factory function to get routing service instance"""
    return SmartRoutingService(db)
