"""
Tests for DEMO_CONNECTIVITY_MODE in routing_service

Verifies:
1. segment_001 -> segment_003 routing works with sequential chain
2. Explicit edges (if any) are not overridden by demo connectivity
3. Demo segments and regular segments are handled independently
"""

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime
from decimal import Decimal

# Create mock segment class for testing
class MockRoadSegment:
    """Mock RoadSegment model for testing without DB"""
    def __init__(self, id: str, length: float = 1500, max_speed: float = 40.0):
        self.id = id
        self.roadName = f"Road {id}"
        self.name = id
        self.length = Decimal(str(length))  # in meters
        self.totalLaneNumber = 2
        self.maximumAllowedSpeed = Decimal(str(max_speed))
        self.roadClass = "Secondary"
        self.startPoint = None
        self.endPoint = None
        self.location = None


class TestDemoConnectivity:
    """Test suite for demo connectivity mode"""
    
    def _create_mock_db_session(self, segments):
        """Create a mock DB session that returns given segments"""
        mock_session = MagicMock()
        mock_query = MagicMock()
        mock_query.all.return_value = segments
        mock_query.filter.return_value.first.return_value = segments[0] if segments else None
        mock_session.query.return_value = mock_query
        mock_session.execute.return_value = []  # No construction zones
        return mock_session
    
    def test_sequential_chain_for_segment_prefix(self):
        """
        Test: segment_001 through segment_010 should form sequential chain
        Expected edges: s001<->s002, s002<->s003, ... s009<->s010
        """
        from app.services.routing_service import SmartRoutingService
        
        # Create mock segments
        segments = [
            MockRoadSegment(f"segment_{i:03d}", length=1000)
            for i in range(1, 11)  # segment_001 to segment_010
        ]
        
        mock_db = self._create_mock_db_session(segments)
        
        with patch.object(SmartRoutingService, '__init__', lambda self, db: None):
            service = SmartRoutingService.__new__(SmartRoutingService)
            service.db = mock_db
            service.prediction_service = MagicMock()
            service.prediction_service.is_ready.return_value = False
            service.feature_service = MagicMock()
            service.feature_service.engineer_features.return_value = None
            
            # Build graph
            from app.services.routing_service import RoadGraph
            service.graph = service._build_graph()
        
        # Verify edges exist
        graph = service.graph
        
        # Check that segment_001 connects to segment_002
        neighbors_001 = graph.get_neighbors("segment_001")
        assert len(neighbors_001) == 1, "segment_001 should have 1 neighbor"
        assert neighbors_001[0][0] == "segment_002", "segment_001 should connect to segment_002"
        
        # Check that segment_003 connects to both segment_002 and segment_004
        neighbors_003 = graph.get_neighbors("segment_003")
        neighbor_ids = [n[0] for n in neighbors_003]
        assert "segment_002" in neighbor_ids, "segment_003 should connect to segment_002"
        assert "segment_004" in neighbor_ids, "segment_003 should connect to segment_004"
        
        # Check total edge count (9 pairs * 2 directions = 18 edges)
        total_edges = sum(len(graph.get_neighbors(seg.id)) for seg in segments)
        assert total_edges == 18, f"Expected 18 edges, got {total_edges}"
    
    def test_route_segment_001_to_003_exists(self):
        """
        Test: Route from segment_001 to segment_003 should be found
        Path should be: segment_001 -> segment_002 -> segment_003
        """
        from app.services.routing_service import SmartRoutingService
        
        segments = [
            MockRoadSegment(f"segment_{i:03d}", length=1000)
            for i in range(1, 11)
        ]
        
        mock_db = self._create_mock_db_session(segments)
        
        with patch.object(SmartRoutingService, '__init__', lambda self, db: None):
            service = SmartRoutingService.__new__(SmartRoutingService)
            service.db = mock_db
            service.prediction_service = MagicMock()
            service.prediction_service.is_ready.return_value = False
            service.feature_service = MagicMock()
            service.feature_service.engineer_features.return_value = None
            service.graph = service._build_graph()
        
        # Find route
        result = service.find_optimal_route("segment_001", "segment_003")
        
        assert result['success'] is True, f"Route should be found, got: {result}"
        assert result['path'] == ["segment_001", "segment_002", "segment_003"], \
            f"Path should be sequential, got: {result['path']}"
    
    def test_mixed_segments_both_chains_connected(self):
        """
        Test: When DB has both demo_* and segment_* segments,
        both chains should be independently connected
        """
        from app.services.routing_service import SmartRoutingService
        
        # Mix of demo and regular segments (matches real DB)
        segments = [
            MockRoadSegment("demo_benthanhmarket"),
            MockRoadSegment("demo_nguyenhue"),
            MockRoadSegment("demo_bitexco"),
            MockRoadSegment("demo_vovantam"),
            MockRoadSegment("demo_hamnghi"),
            MockRoadSegment("segment_001"),
            MockRoadSegment("segment_002"),
            MockRoadSegment("segment_003"),
        ]
        
        mock_db = self._create_mock_db_session(segments)
        
        with patch.object(SmartRoutingService, '__init__', lambda self, db: None):
            service = SmartRoutingService.__new__(SmartRoutingService)
            service.db = mock_db
            service.prediction_service = MagicMock()
            service.prediction_service.is_ready.return_value = False
            service.feature_service = MagicMock()
            service.feature_service.engineer_features.return_value = None
            service.graph = service._build_graph()
        
        graph = service.graph
        
        # Demo segments should be connected
        demo_neighbors = graph.get_neighbors("demo_benthanhmarket")
        assert len(demo_neighbors) > 0, "demo_benthanhmarket should have neighbors"
        
        # Regular segments should also be connected
        segment_neighbors = graph.get_neighbors("segment_001")
        assert len(segment_neighbors) == 1, "segment_001 should have 1 neighbor"
        assert segment_neighbors[0][0] == "segment_002", "segment_001 should connect to segment_002"
    
    def test_route_across_segment_chain_works(self):
        """
        Test: Route from segment_001 to segment_005 should work
        """
        from app.services.routing_service import SmartRoutingService
        
        # Create demo segments
        demo_segments = [
            MockRoadSegment("demo_benthanhmarket"),
            MockRoadSegment("demo_nguyenhue"),
            MockRoadSegment("demo_bitexco"),
            MockRoadSegment("demo_vovantam"),
        ]
        # Create regular segments
        regular_segments = [
            MockRoadSegment(f"segment_{i:03d}", length=1000)
            for i in range(1, 6)
        ]
        segments = demo_segments + regular_segments
        
        mock_db = self._create_mock_db_session(segments)
        
        with patch.object(SmartRoutingService, '__init__', lambda self, db: None):
            service = SmartRoutingService.__new__(SmartRoutingService)
            service.db = mock_db
            service.prediction_service = MagicMock()
            service.prediction_service.is_ready.return_value = False
            service.feature_service = MagicMock()
            service.feature_service.engineer_features.return_value = None
            service.graph = service._build_graph()
        
        # Route within segment chain
        result = service.find_optimal_route("segment_001", "segment_005")
        
        assert result['success'] is True, f"Route should be found, got: {result}"
        assert len(result['path']) == 5, f"Path should have 5 segments, got: {result['path']}"
    
    def test_no_route_between_demo_and_segment_chains(self):
        """
        Test: Demo and segment chains are separate - no route between them
        (This is expected behavior - they represent different road networks)
        """
        from app.services.routing_service import SmartRoutingService
        
        segments = [
            MockRoadSegment("demo_benthanhmarket"),
            MockRoadSegment("demo_nguyenhue"),
            MockRoadSegment("demo_bitexco"),
            MockRoadSegment("demo_vovantam"),
            MockRoadSegment("segment_001"),
            MockRoadSegment("segment_002"),
        ]
        
        mock_db = self._create_mock_db_session(segments)
        
        with patch.object(SmartRoutingService, '__init__', lambda self, db: None):
            service = SmartRoutingService.__new__(SmartRoutingService)
            service.db = mock_db
            service.prediction_service = MagicMock()
            service.prediction_service.is_ready.return_value = False
            service.feature_service = MagicMock()
            service.feature_service.engineer_features.return_value = None
            service.graph = service._build_graph()
        
        # Try route from demo to segment - should fail
        result = service.find_optimal_route("demo_benthanhmarket", "segment_001")
        
        assert result['success'] is False, "Route between different networks should not exist"
    
    def test_graph_stats_logging(self):
        """
        Test: Graph builder logs correct statistics
        """
        from app.services.routing_service import SmartRoutingService
        import logging
        
        segments = [
            MockRoadSegment("demo_benthanhmarket"),
            MockRoadSegment("demo_nguyenhue"),
            MockRoadSegment("demo_bitexco"),
            MockRoadSegment("demo_vovantam"),
            MockRoadSegment("segment_001"),
            MockRoadSegment("segment_002"),
            MockRoadSegment("segment_003"),
        ]
        
        mock_db = self._create_mock_db_session(segments)
        
        with patch.object(SmartRoutingService, '__init__', lambda self, db: None):
            with patch('app.services.routing_service.logger') as mock_logger:
                service = SmartRoutingService.__new__(SmartRoutingService)
                service.db = mock_db
                service.prediction_service = MagicMock()
                service.feature_service = MagicMock()
                service.graph = service._build_graph()
                
                # Verify logger was called with graph stats
                mock_logger.info.assert_called()
                call_args = mock_logger.info.call_args
                
                assert 'extra' in call_args.kwargs
                extra = call_args.kwargs['extra']
                assert 'segment_count' in extra
                assert 'edge_count' in extra
                assert 'demo_connectivity_used' in extra


class TestEdgeCases:
    """Edge case tests"""
    
    def _create_mock_db_session(self, segments):
        mock_session = MagicMock()
        mock_query = MagicMock()
        mock_query.all.return_value = segments
        mock_query.filter.return_value.first.return_value = segments[0] if segments else None
        mock_session.query.return_value = mock_query
        mock_session.execute.return_value = []
        return mock_session
    
    def test_empty_segments(self):
        """Test with no segments"""
        from app.services.routing_service import SmartRoutingService
        
        mock_db = self._create_mock_db_session([])
        
        with patch.object(SmartRoutingService, '__init__', lambda self, db: None):
            service = SmartRoutingService.__new__(SmartRoutingService)
            service.db = mock_db
            service.prediction_service = MagicMock()
            service.feature_service = MagicMock()
            service.graph = service._build_graph()
        
        assert len(service.graph.get_all_segments()) == 0
    
    def test_single_segment(self):
        """Test with single segment - no edges possible"""
        from app.services.routing_service import SmartRoutingService
        
        segments = [MockRoadSegment("segment_001")]
        mock_db = self._create_mock_db_session(segments)
        
        with patch.object(SmartRoutingService, '__init__', lambda self, db: None):
            service = SmartRoutingService.__new__(SmartRoutingService)
            service.db = mock_db
            service.prediction_service = MagicMock()
            service.feature_service = MagicMock()
            service.graph = service._build_graph()
        
        assert len(service.graph.get_all_segments()) == 1
        assert len(service.graph.get_neighbors("segment_001")) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
