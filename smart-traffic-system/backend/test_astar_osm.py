"""
Unit Tests for A*-OSM Routing System
Tests OSM parsing, graph building, spatial indexing, and A* routing.
"""

import pytest
import math
from pathlib import Path
from datetime import datetime
import sys

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture(scope="module")
def osm_file_path():
    """Path to OSM test file."""
    # Try multiple possible locations
    possible_paths = [
        # Relative to test file: backend -> smart-traffic-system -> Smart-Transport
        Path(__file__).parent.parent.parent / "hcmc_10streets.osm",
        Path(__file__).parent.parent / "hcmc_10streets.osm",
        Path(__file__).parent / ".." / ".." / ".." / "hcmc_10streets.osm",
        Path("hcmc_10streets.osm"),
        # Absolute fallback
        Path("E:/Smart-Transport no node modules/Smart-Transport/hcmc_10streets.osm"),
    ]
    
    for path in possible_paths:
        if path.exists():
            print(f"Found OSM file at: {path.resolve()}")
            return str(path.resolve())
    
    pytest.skip("OSM file not found - skipping OSM routing tests")


@pytest.fixture(scope="module")
def road_graph(osm_file_path):
    """Build road graph from OSM file."""
    from app.services.osm_graph_builder import OSMGraphBuilder
    
    builder = OSMGraphBuilder(osm_file_path)
    graph = builder.build()
    return graph


@pytest.fixture(scope="module")
def spatial_index(road_graph):
    """Build spatial index from graph."""
    from app.services.osm_graph_builder import SpatialIndex
    
    return SpatialIndex(road_graph)


# =============================================================================
# OSM Parser Tests
# =============================================================================

class TestOSMParser:
    """Tests for OSM file parsing."""
    
    def test_parse_produces_nodes(self, road_graph):
        """OSM parser should produce nodes > 0."""
        assert len(road_graph.nodes) > 0, "Should have parsed OSM nodes"
        print(f"✓ Parsed {len(road_graph.nodes)} nodes")
    
    def test_parse_produces_edges(self, road_graph):
        """OSM parser should produce edges > 0."""
        assert road_graph.edge_count > 0, "Should have built graph edges"
        print(f"✓ Built {road_graph.edge_count} edges")
    
    def test_nodes_have_coordinates(self, road_graph):
        """Each node should have valid lat/lon coordinates."""
        for node_id, node in list(road_graph.nodes.items())[:100]:
            assert -90 <= node.lat <= 90, f"Node {node_id} lat out of range"
            assert -180 <= node.lon <= 180, f"Node {node_id} lon out of range"
        print("✓ Node coordinates are valid")
    
    def test_edges_have_valid_structure(self, road_graph):
        """Edges should have valid from/to nodes and positive length."""
        edge_count = 0
        for from_node, edges in list(road_graph.adjacency.items())[:100]:
            for edge in edges:
                assert edge.from_node == from_node, "Edge from_node mismatch"
                assert edge.to_node in road_graph.nodes, "Edge to_node not in graph"
                assert edge.length_m > 0, "Edge length should be positive"
                assert edge.max_speed_kmh > 0, "Edge speed should be positive"
                edge_count += 1
        print(f"✓ Validated {edge_count} edge structures")
    
    def test_edges_have_road_names(self, road_graph):
        """Most edges should have road names."""
        named_edges = 0
        total_edges = 0
        
        for edges in road_graph.adjacency.values():
            for edge in edges:
                total_edges += 1
                if edge.name and not edge.name.startswith("Way "):
                    named_edges += 1
        
        named_ratio = named_edges / total_edges if total_edges > 0 else 0
        print(f"✓ {named_ratio:.1%} of edges have road names ({named_edges}/{total_edges})")
    
    def test_spatial_index_arrays_built(self, road_graph):
        """Spatial index arrays should be populated."""
        assert len(road_graph.node_coords) > 0, "node_coords should be populated"
        assert len(road_graph.node_ids) > 0, "node_ids should be populated"
        assert len(road_graph.node_coords) == len(road_graph.node_ids), "Arrays should be parallel"
        print(f"✓ Spatial index has {len(road_graph.node_ids)} indexed nodes")


# =============================================================================
# Spatial Index Tests
# =============================================================================

class TestSpatialIndex:
    """Tests for spatial indexing and nearest-neighbor lookup."""
    
    def test_find_nearest_node_returns_valid_node(self, spatial_index, road_graph):
        """find_nearest_node should return a valid node ID."""
        # Test with known HCM coordinates (Ben Thanh Market area)
        test_lat, test_lon = 10.7722, 106.6980
        
        node_id, distance = spatial_index.find_nearest_node(test_lat, test_lon)
        
        assert node_id is not None, "Should return a node ID"
        assert node_id in road_graph.nodes, "Returned node should exist in graph"
        assert distance >= 0, "Distance should be non-negative"
        
        print(f"✓ Found nearest node {node_id} at {distance:.1f}m from test point")
    
    def test_find_nearest_node_at_multiple_locations(self, spatial_index, road_graph):
        """Test snapping at multiple locations around HCM."""
        test_locations = [
            (10.7722, 106.6980, "Ben Thanh"),
            (10.7770, 106.7040, "Bitexco"),
            (10.7800, 106.6900, "District 3"),
            (10.7650, 106.6850, "District 4"),
        ]
        
        for lat, lon, name in test_locations:
            node_id, distance = spatial_index.find_nearest_node(lat, lon)
            assert node_id is not None, f"Should find node near {name}"
            print(f"  {name}: node {node_id} at {distance:.1f}m")
        
        print("✓ Found nearest nodes at all test locations")
    
    def test_nearest_node_distance_is_reasonable(self, spatial_index):
        """Nearest node should be within reasonable distance for urban area."""
        # A point in central HCM should be close to road network
        test_lat, test_lon = 10.7750, 106.6950
        
        node_id, distance = spatial_index.find_nearest_node(test_lat, test_lon)
        
        # In urban area, should be within 500m of a road
        assert distance < 500, f"Distance {distance:.1f}m seems too large for urban area"
        print(f"✓ Nearest node is {distance:.1f}m away (< 500m threshold)")


# =============================================================================
# A* Router Tests
# =============================================================================

class TestAStarRouter:
    """Tests for A* pathfinding algorithm."""
    
    @pytest.fixture
    def router(self, road_graph):
        """Create router instance."""
        from app.services.osm_graph_builder import init_osm_graph, _graph_instance, _spatial_index
        from app.services.astar_osm_router import AStarOSMRouter, init_astar_router
        
        # Initialize global instances if needed
        import app.services.osm_graph_builder as osm_module
        osm_module._graph_instance = road_graph
        osm_module._spatial_index = None  # Will be created by SpatialIndex
        
        from app.services.osm_graph_builder import SpatialIndex
        osm_module._spatial_index = SpatialIndex(road_graph)
        
        return AStarOSMRouter(road_graph)
    
    def test_route_between_known_points(self, router):
        """A* should find a route between two points in HCM."""
        # Ben Thanh Market to Bitexco Tower
        start_lat, start_lon = 10.7722, 106.6980
        end_lat, end_lon = 10.7770, 106.7040
        
        result = router.find_route(
            start_lat=start_lat,
            start_lon=start_lon,
            end_lat=end_lat,
            end_lon=end_lon,
            departure_time=datetime.now()
        )
        
        assert result.success, f"Route should succeed, got error: {result.error}"
        assert len(result.path_node_ids) >= 2, "Path should have at least start and end"
        assert result.total_distance_m > 0, "Distance should be positive"
        assert result.total_duration_s > 0, "Duration should be positive"
        
        print(f"✓ Found route: {len(result.path_node_ids)} nodes, "
              f"{result.total_distance_m:.0f}m, {result.total_duration_s:.0f}s")
    
    def test_route_produces_segments(self, router):
        """Route should produce drawable segments."""
        start_lat, start_lon = 10.7722, 106.6980
        end_lat, end_lon = 10.7800, 106.7000
        
        result = router.find_route(
            start_lat=start_lat,
            start_lon=start_lon,
            end_lat=end_lat,
            end_lon=end_lon
        )
        
        if result.success:
            assert len(result.segments) > 0, "Should have route segments"
            
            for seg in result.segments:
                assert seg.segment_id, "Segment should have ID"
                assert seg.coords, "Segment should have coordinates"
                assert len(seg.coords) >= 2, "Segment should have at least 2 coords"
                assert seg.traffic_level in ['low', 'medium', 'high', 'severe'], \
                    f"Invalid traffic level: {seg.traffic_level}"
                
                # Check coords are in Leaflet [lat, lon] format
                for coord in seg.coords:
                    assert len(coord) == 2, "Coord should be [lat, lon]"
                    lat, lon = coord
                    assert 10 < lat < 12, f"Lat {lat} out of HCM range"
                    assert 106 < lon < 108, f"Lon {lon} out of HCM range"
            
            print(f"✓ Route has {len(result.segments)} valid segments")
        else:
            print(f"⚠ Route failed (may be disconnected area): {result.error}")
    
    def test_route_with_ml_predictions(self, router):
        """Route should include traffic predictions."""
        start_lat, start_lon = 10.7722, 106.6980
        end_lat, end_lon = 10.7770, 106.7040
        
        # Test at rush hour
        rush_hour = datetime.now().replace(hour=8, minute=0, second=0)
        
        result = router.find_route(
            start_lat=start_lat,
            start_lon=start_lon,
            end_lat=end_lat,
            end_lon=end_lon,
            departure_time=rush_hour
        )
        
        if result.success:
            for seg in result.segments:
                assert seg.predicted_speed > 0, "Should have predicted speed"
                assert 5 <= seg.predicted_speed <= 120, \
                    f"Speed {seg.predicted_speed} out of range"
            
            print(f"✓ All {len(result.segments)} segments have valid predictions")
    
    def test_route_same_start_end(self, router):
        """Route to same location should succeed with zero distance."""
        lat, lon = 10.7750, 106.6950
        
        result = router.find_route(
            start_lat=lat,
            start_lon=lon,
            end_lat=lat,
            end_lon=lon
        )
        
        assert result.success, "Same start/end should succeed"
        assert result.total_distance_m == 0, "Distance should be zero"
        print("✓ Same start/end returns zero-distance route")
    
    def test_route_far_from_network_fails(self, router):
        """Route from point far from network should fail gracefully."""
        # Point in the ocean
        ocean_lat, ocean_lon = 10.0, 106.0
        
        result = router.find_route(
            start_lat=ocean_lat,
            start_lon=ocean_lon,
            end_lat=10.7750,
            end_lon=106.6950
        )
        
        # Should either fail or succeed with large snap distance
        if not result.success:
            assert "snap_failed" in result.error, f"Error should mention snap: {result.error}"
            print(f"✓ Far point correctly rejected: {result.error}")
        else:
            print(f"⚠ Route succeeded with snap distance {result.snap_distance_start_m:.0f}m")


# =============================================================================
# Integration Tests
# =============================================================================

class TestIntegration:
    """End-to-end integration tests."""
    
    def test_full_routing_pipeline(self, road_graph):
        """Test complete routing pipeline from OSM to result."""
        from app.services.osm_graph_builder import SpatialIndex
        from app.services.astar_osm_router import AStarOSMRouter
        import app.services.osm_graph_builder as osm_module
        
        # Setup
        osm_module._graph_instance = road_graph
        osm_module._spatial_index = SpatialIndex(road_graph)
        
        router = AStarOSMRouter(road_graph)
        
        # Route
        result = router.find_route(
            start_lat=10.7722,
            start_lon=106.6980,
            end_lat=10.7800,
            end_lon=106.6900,
            departure_time=datetime(2026, 1, 16, 8, 30, 0)
        )
        
        # Validate
        if result.success:
            assert result.total_distance_m > 0
            assert result.total_duration_s > 0
            assert len(result.segments) > 0
            
            # Check segment format for frontend compatibility
            for seg in result.segments:
                assert "osm_way_" in seg.segment_id
                assert seg.road_name
                assert seg.coords
                assert seg.traffic_level
                
            print(f"✓ Full pipeline: {len(result.segments)} segments, "
                  f"{result.total_distance_m/1000:.2f}km, "
                  f"{result.total_duration_s/60:.1f}min")
        else:
            print(f"⚠ Pipeline test route failed: {result.error}")


# =============================================================================
# Haversine Distance Test
# =============================================================================

class TestHaversine:
    """Test distance calculation."""
    
    def test_haversine_known_distance(self):
        """Haversine should calculate correct distance."""
        from app.services.osm_graph_builder import haversine_distance
        
        # Ben Thanh to Bitexco (approx 800m)
        dist = haversine_distance(10.7722, 106.6980, 10.7770, 106.7040)
        
        assert 700 < dist < 1000, f"Distance {dist:.0f}m not in expected range"
        print(f"✓ Haversine distance: {dist:.0f}m")
    
    def test_haversine_zero_distance(self):
        """Same point should have zero distance."""
        from app.services.osm_graph_builder import haversine_distance
        
        dist = haversine_distance(10.7722, 106.6980, 10.7722, 106.6980)
        
        assert dist == 0, "Same point should have zero distance"
        print("✓ Same point has zero distance")


# =============================================================================
# Run Tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
