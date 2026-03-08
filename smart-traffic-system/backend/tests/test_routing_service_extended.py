"""
Extended unit tests for SmartRoutingService

Tests additional routing service internals with mocked dependencies.
Focuses on cost calculation, heuristics, and path reconstruction.
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime, timedelta
from decimal import Decimal

from app.services.routing_service import RoadGraph, SmartRoutingService


class TestSmartRoutingServiceWithMockedDeps:
    """Test SmartRoutingService methods with mocked dependencies"""
    
    @pytest.fixture
    def mock_db_empty(self):
        """Create empty mock database"""
        mock_db = Mock()
        mock_db.query.return_value.all.return_value = []
        return mock_db
    
    @pytest.fixture
    def routing_service_empty(self, mock_db_empty):
        """Create routing service with empty database"""
        with patch('app.services.routing_service.TrafficPredictionService') as mock_pred:
            with patch('app.services.routing_service.FeatureEngineeringService') as mock_feat:
                mock_pred.return_value.is_ready.return_value = False
                mock_feat.return_value.engineer_features.return_value = None
                
                service = SmartRoutingService(mock_db_empty)
                return service
    
    def test_service_initialization_with_empty_db(self, routing_service_empty):
        """Test service initializes correctly with empty database"""
        assert routing_service_empty is not None
        assert isinstance(routing_service_empty.graph, RoadGraph)
        assert len(routing_service_empty.graph.get_all_segments()) == 0


class TestCalculateSegmentCost:
    """Test _calculate_segment_cost method"""
    
    @pytest.fixture
    def service_with_graph(self):
        """Create routing service with pre-populated graph"""
        mock_db = Mock()
        mock_db.query.return_value.all.return_value = []
        
        with patch('app.services.routing_service.TrafficPredictionService') as mock_pred:
            with patch('app.services.routing_service.FeatureEngineeringService') as mock_feat:
                mock_pred_instance = Mock()
                mock_pred_instance.is_ready.return_value = False
                mock_pred.return_value = mock_pred_instance
                
                mock_feat_instance = Mock()
                mock_feat_instance.engineer_features.return_value = None
                mock_feat.return_value = mock_feat_instance
                
                service = SmartRoutingService(mock_db)
                
                # Manually add segments to graph for testing
                service.graph.add_segment("seg_001", {
                    "id": "seg_001",
                    "name": "Test Street",
                    "max_speed": 50.0
                })
                service.graph.add_segment("seg_002", {
                    "id": "seg_002", 
                    "name": "Another Street",
                    "max_speed": 40.0
                })
                
                return service
    
    def test_segment_cost_missing_segment_returns_infinity(self, service_with_graph):
        """Test cost calculation returns infinity for missing segment"""
        arrival_time = datetime.now()
        incidents = {}
        
        cost = service_with_graph._calculate_segment_cost(
            "nonexistent_segment", 1.0, arrival_time, incidents
        )
        
        assert cost == float('inf')
    
    def test_segment_cost_fallback_mode(self, service_with_graph):
        """Test cost calculation in fallback mode (no ML prediction)"""
        arrival_time = datetime.now()
        incidents = {}
        distance = 2.0  # 2 km
        
        cost = service_with_graph._calculate_segment_cost(
            "seg_001", distance, arrival_time, incidents
        )
        
        # Should return a reasonable cost (not infinity)
        assert cost != float('inf')
        assert cost > 0
        
        # With 50 km/h max_speed * 0.7 fallback = 35 km/h
        # 2 km / 35 km/h = 0.057 hours = 3.43 minutes (base)
        # With congestion factor ~1.6 (0.3 * 2 + 1), should be ~5.5 minutes
        assert 2 < cost < 15  # Reasonable range for 2km
    
    def test_segment_cost_with_incidents(self, service_with_graph):
        """Test that incidents increase segment cost"""
        arrival_time = datetime.now()
        distance = 1.0  # 1 km
        
        # Without incidents
        cost_no_incident = service_with_graph._calculate_segment_cost(
            "seg_001", distance, arrival_time, {}
        )
        
        # With accident incident
        incidents = {
            "seg_001": [
                {"type": "accident", "severity": 2}
            ]
        }
        cost_with_accident = service_with_graph._calculate_segment_cost(
            "seg_001", distance, arrival_time, incidents
        )
        
        # With construction incident
        incidents_construction = {
            "seg_001": [
                {"type": "construction"}
            ]
        }
        cost_with_construction = service_with_graph._calculate_segment_cost(
            "seg_001", distance, arrival_time, incidents_construction
        )
        
        # Accidents should have higher penalty than construction
        assert cost_with_accident > cost_no_incident
        assert cost_with_construction > cost_no_incident
        assert cost_with_accident > cost_with_construction  # Accidents more severe


class TestHeuristic:
    """Test _heuristic method"""
    
    @pytest.fixture
    def service_with_numbered_segments(self):
        """Create service with numbered segments for heuristic testing"""
        mock_db = Mock()
        mock_db.query.return_value.all.return_value = []
        
        with patch('app.services.routing_service.TrafficPredictionService') as mock_pred:
            with patch('app.services.routing_service.FeatureEngineeringService') as mock_feat:
                mock_pred.return_value.is_ready.return_value = False
                mock_feat.return_value.engineer_features.return_value = None
                
                service = SmartRoutingService(mock_db)
                
                # Add segments with numbered IDs
                for i in range(1, 6):
                    service.graph.add_segment(f"segment_{i:03d}", {
                        "id": f"segment_{i:03d}",
                        "name": f"Street {i}",
                        "max_speed": 50.0
                    })
                
                return service
    
    def test_heuristic_same_segment_returns_zero(self, service_with_numbered_segments):
        """Test heuristic returns 0 for same segment"""
        h = service_with_numbered_segments._heuristic("segment_001", "segment_001")
        assert h == 0
    
    def test_heuristic_adjacent_segments(self, service_with_numbered_segments):
        """Test heuristic for adjacent segments"""
        h = service_with_numbered_segments._heuristic("segment_001", "segment_002")
        
        # 1 segment apart, ~1.5km, 30km/h => ~3 minutes
        assert h > 0
        assert h < 10  # Should be less than 10 minutes for adjacent
    
    def test_heuristic_distant_segments(self, service_with_numbered_segments):
        """Test heuristic for distant segments"""
        h_near = service_with_numbered_segments._heuristic("segment_001", "segment_002")
        h_far = service_with_numbered_segments._heuristic("segment_001", "segment_005")
        
        # Further segments should have higher heuristic
        assert h_far > h_near
    
    def test_heuristic_missing_segment_returns_zero(self, service_with_numbered_segments):
        """Test heuristic returns 0 for missing segment"""
        h = service_with_numbered_segments._heuristic("nonexistent", "segment_001")
        assert h == 0
        
        h = service_with_numbered_segments._heuristic("segment_001", "nonexistent")
        assert h == 0
    
    def test_heuristic_non_numbered_segment(self, service_with_numbered_segments):
        """Test heuristic with non-numbered segment ID format"""
        # Add a segment with different naming
        service_with_numbered_segments.graph.add_segment("demo_bitexco", {
            "id": "demo_bitexco",
            "name": "Bitexco",
            "max_speed": 40.0
        })
        
        # Should return 0 (fallback) when segment number can't be parsed
        h = service_with_numbered_segments._heuristic("demo_bitexco", "segment_001")
        assert h == 0


class TestFindOptimalRoute:
    """Test find_optimal_route method"""
    
    @pytest.fixture
    def service_with_connected_graph(self):
        """Create service with connected graph for routing tests"""
        mock_db = Mock()
        mock_db.query.return_value.all.return_value = []
        
        with patch('app.services.routing_service.TrafficPredictionService') as mock_pred:
            with patch('app.services.routing_service.FeatureEngineeringService') as mock_feat:
                mock_pred_instance = Mock()
                mock_pred_instance.is_ready.return_value = False
                mock_pred.return_value = mock_pred_instance
                
                mock_feat_instance = Mock()
                mock_feat_instance.engineer_features.return_value = None
                mock_feat.return_value = mock_feat_instance
                
                service = SmartRoutingService(mock_db)
                
                # Add connected segments: A -> B -> C
                for seg_id in ["seg_A", "seg_B", "seg_C"]:
                    service.graph.add_segment(seg_id, {
                        "id": seg_id,
                        "name": f"Street {seg_id}",
                        "max_speed": 50.0
                    })
                
                # Add connections
                service.graph.add_connection("seg_A", "seg_B", 1.0)
                service.graph.add_connection("seg_B", "seg_C", 1.5)
                
                return service
    
    def test_route_nonexistent_origin(self, service_with_connected_graph):
        """Test routing with non-existent origin returns error"""
        result = service_with_connected_graph.find_optimal_route(
            "nonexistent", "seg_B"
        )
        
        assert result['success'] is False
        assert 'not found' in result['error'].lower()
    
    def test_route_nonexistent_destination(self, service_with_connected_graph):
        """Test routing with non-existent destination returns error"""
        result = service_with_connected_graph.find_optimal_route(
            "seg_A", "nonexistent"
        )
        
        assert result['success'] is False
        assert 'not found' in result['error'].lower()
    
    def test_route_successful_simple_path(self, service_with_connected_graph):
        """Test successful routing on simple path"""
        result = service_with_connected_graph.find_optimal_route(
            "seg_A", "seg_C"
        )
        
        assert result['success'] is True
        assert 'segments' in result
        assert len(result['segments']) >= 2  # At least start and end


class TestReconstructPath:
    """Test _reconstruct_path method"""
    
    @pytest.fixture
    def mock_service(self):
        """Create minimal routing service for path reconstruction"""
        mock_db = Mock()
        mock_db.query.return_value.all.return_value = []
        
        with patch('app.services.routing_service.TrafficPredictionService') as mock_pred:
            with patch('app.services.routing_service.FeatureEngineeringService') as mock_feat:
                mock_pred.return_value.is_ready.return_value = False
                mock_feat.return_value.engineer_features.return_value = None
                
                return SmartRoutingService(mock_db)
    
    def test_reconstruct_single_segment(self, mock_service):
        """Test path reconstruction with single segment"""
        came_from = {}
        current = "seg_A"
        
        path = mock_service._reconstruct_path(came_from, current)
        
        assert path == ["seg_A"]
    
    def test_reconstruct_two_segments(self, mock_service):
        """Test path reconstruction with two segments"""
        came_from = {"seg_B": "seg_A"}
        current = "seg_B"
        
        path = mock_service._reconstruct_path(came_from, current)
        
        assert path == ["seg_A", "seg_B"]
    
    def test_reconstruct_chain_path(self, mock_service):
        """Test path reconstruction with chain A -> B -> C -> D"""
        came_from = {
            "seg_B": "seg_A",
            "seg_C": "seg_B",
            "seg_D": "seg_C"
        }
        current = "seg_D"
        
        path = mock_service._reconstruct_path(came_from, current)
        
        assert path == ["seg_A", "seg_B", "seg_C", "seg_D"]


class TestRoadGraphExtended:
    """Extended tests for RoadGraph data structure"""
    
    def test_graph_isolation(self):
        """Test that two graph instances are isolated"""
        graph1 = RoadGraph()
        graph2 = RoadGraph()
        
        graph1.add_segment("seg_1", {"id": "seg_1"})
        
        assert "seg_1" in graph1.segment_info
        assert "seg_1" not in graph2.segment_info
    
    def test_graph_connection_ordering(self):
        """Test that connections maintain order"""
        graph = RoadGraph()
        graph.add_segment("center", {"id": "center"})
        graph.add_segment("north", {"id": "north"})
        graph.add_segment("east", {"id": "east"})
        graph.add_segment("south", {"id": "south"})
        
        graph.add_connection("center", "north", 1.0)
        graph.add_connection("center", "east", 2.0)
        graph.add_connection("center", "south", 3.0)
        
        neighbors = graph.get_neighbors("center")
        
        # Should maintain insertion order
        assert neighbors[0] == ("north", 1.0)
        assert neighbors[1] == ("east", 2.0)
        assert neighbors[2] == ("south", 3.0)
    
    def test_graph_segment_update(self):
        """Test that adding same segment updates info"""
        graph = RoadGraph()
        
        graph.add_segment("seg_1", {"id": "seg_1", "name": "Old Name"})
        graph.add_segment("seg_1", {"id": "seg_1", "name": "New Name"})
        
        # Info should be updated
        assert graph.segment_info["seg_1"]["name"] == "New Name"
        
        # But adjacency list shouldn't duplicate
        assert len(graph.get_all_segments()) == 1


class TestRoutingWithMLPrediction:
    """Test routing with mocked ML predictions"""
    
    @pytest.fixture
    def service_with_ml(self):
        """Create service with mocked ML prediction"""
        mock_db = Mock()
        mock_db.query.return_value.all.return_value = []
        
        with patch('app.services.routing_service.TrafficPredictionService') as mock_pred:
            with patch('app.services.routing_service.FeatureEngineeringService') as mock_feat:
                # ML prediction available
                mock_pred_instance = Mock()
                mock_pred_instance.is_ready.return_value = True
                mock_pred_instance.predict.return_value = {
                    'predicted_speed': 35.0,
                    'congestion_probability': 0.3
                }
                mock_pred.return_value = mock_pred_instance
                
                # Feature engineering returns features
                mock_feat_instance = Mock()
                mock_feat_instance.engineer_features.return_value = {
                    'hour': 9,
                    'is_rush_hour': 1,
                    'historical_avg_speed': 40.0
                }
                mock_feat.return_value = mock_feat_instance
                
                service = SmartRoutingService(mock_db)
                
                # Add segments
                service.graph.add_segment("seg_A", {
                    "id": "seg_A",
                    "name": "Start",
                    "max_speed": 60.0
                })
                service.graph.add_segment("seg_B", {
                    "id": "seg_B",
                    "name": "End",
                    "max_speed": 60.0
                })
                service.graph.add_connection("seg_A", "seg_B", 1.0)
                
                return service
    
    def test_ml_prediction_used_in_cost(self, service_with_ml):
        """Test that ML prediction affects routing cost"""
        arrival_time = datetime.now()
        
        cost = service_with_ml._calculate_segment_cost(
            "seg_A", 1.0, arrival_time, {}
        )
        
        # With ML prediction:
        # predicted_speed = 35 km/h
        # 1 km / 35 km/h = 0.0286 hours = 1.71 minutes (base)
        # congestion_factor = 1 + (0.3 * 2) = 1.6
        # cost = 1.71 * 1.6 = ~2.74 minutes
        assert 1 < cost < 10


class TestRoutingNoPath:
    """Test routing when no path exists"""
    
    @pytest.fixture
    def service_disconnected(self):
        """Create service with disconnected graph"""
        mock_db = Mock()
        mock_db.query.return_value.all.return_value = []
        
        with patch('app.services.routing_service.TrafficPredictionService') as mock_pred:
            with patch('app.services.routing_service.FeatureEngineeringService') as mock_feat:
                mock_pred.return_value.is_ready.return_value = False
                mock_feat.return_value.engineer_features.return_value = None
                
                service = SmartRoutingService(mock_db)
                
                # Add disconnected segments (no path between them)
                service.graph.add_segment("island_A", {
                    "id": "island_A", "name": "Island A", "max_speed": 50.0
                })
                service.graph.add_segment("island_B", {
                    "id": "island_B", "name": "Island B", "max_speed": 50.0
                })
                # No connections added - islands are disconnected
                
                return service
    
    def test_no_path_between_disconnected_segments(self, service_disconnected):
        """Test routing returns error when segments are disconnected"""
        result = service_disconnected.find_optimal_route("island_A", "island_B")
        
        assert result['success'] is False
        assert 'no route' in result['error'].lower() or 'not found' in result['error'].lower()
