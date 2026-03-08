"""
OSM Graph Builder for A* Routing
Parses OSM XML and builds a drivable road network graph.

Phase 1: OSM parse → adjacency → KDTree
"""

import xml.etree.ElementTree as ET
import math
from typing import Dict, List, Tuple, Optional, Set, NamedTuple
from dataclasses import dataclass, field
from pathlib import Path
import pickle
import time

from app.core.logging import get_logger

logger = get_logger(__name__)


# =============================================================================
# Data Structures
# =============================================================================

@dataclass
class OSMNode:
    """A node in the OSM graph (intersection or waypoint)"""
    id: int
    lat: float
    lon: float


@dataclass  
class OSMEdge:
    """A directed edge in the road network"""
    from_node: int
    to_node: int
    way_id: int
    length_m: float  # meters
    geometry: List[Tuple[float, float]]  # [(lat, lon), ...] - full polyline
    highway_type: str  # e.g., 'primary', 'secondary', 'residential'
    name: str
    oneway: bool
    max_speed_kmh: float  # inferred or explicit


@dataclass
class RoadGraph:
    """Complete road network graph"""
    nodes: Dict[int, OSMNode] = field(default_factory=dict)
    adjacency: Dict[int, List[OSMEdge]] = field(default_factory=dict)  # from_node -> [edges]
    edge_count: int = 0
    
    # Spatial index (built separately)
    node_coords: List[Tuple[float, float]] = field(default_factory=list)  # [(lat, lon), ...]
    node_ids: List[int] = field(default_factory=list)  # parallel array of node IDs


# =============================================================================
# Constants
# =============================================================================

# Default speeds by highway type (km/h) - used when no maxspeed tag
DEFAULT_SPEEDS = {
    'motorway': 100,
    'motorway_link': 60,
    'trunk': 80,
    'trunk_link': 50,
    'primary': 60,
    'primary_link': 40,
    'secondary': 50,
    'secondary_link': 35,
    'tertiary': 40,
    'tertiary_link': 30,
    'residential': 30,
    'living_street': 20,
    'service': 20,
    'unclassified': 30,
    'road': 30,
}

# Highway types we consider drivable
DRIVABLE_HIGHWAYS = set(DEFAULT_SPEEDS.keys())


# =============================================================================
# Haversine Distance
# =============================================================================

def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate distance between two coordinates using Haversine formula.
    Returns distance in meters.
    """
    R = 6371000  # Earth's radius in meters
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    a = (math.sin(delta_lat / 2) ** 2 +
         math.cos(lat1_rad) * math.cos(lat2_rad) *
         math.sin(delta_lon / 2) ** 2)
    c = 2 * math.asin(math.sqrt(a))
    
    return R * c


# =============================================================================
# OSM Parser
# =============================================================================

class OSMGraphBuilder:
    """
    Parses OSM XML file and builds a road network graph for A* routing.
    """
    
    def __init__(self, osm_file_path: str):
        self.osm_file_path = Path(osm_file_path)
        self.graph = RoadGraph()
        self._way_nodes: Dict[int, List[int]] = {}  # way_id -> [node_ids]
        self._way_tags: Dict[int, Dict[str, str]] = {}  # way_id -> {tag_key: value}
        
    def build(self) -> RoadGraph:
        """
        Main entry point: parse OSM and build the complete graph.
        """
        start_time = time.time()
        
        logger.info("Starting OSM graph build", extra={"file": str(self.osm_file_path)})
        
        if not self.osm_file_path.exists():
            raise FileNotFoundError(f"OSM file not found: {self.osm_file_path}")
        
        # Phase 1: Parse XML
        self._parse_osm()
        
        # Phase 2: Build edges from ways
        self._build_edges()
        
        # Phase 3: Build spatial index arrays
        self._build_spatial_index()
        
        elapsed = time.time() - start_time
        
        logger.info(
            "OSM graph build complete",
            extra={
                "nodes": len(self.graph.nodes),
                "edges": self.graph.edge_count,
                "elapsed_seconds": round(elapsed, 2)
            }
        )
        
        return self.graph
    
    def _parse_osm(self):
        """Parse OSM XML file using iterative parsing for memory efficiency."""
        logger.info("Parsing OSM XML...")
        
        context = ET.iterparse(self.osm_file_path, events=('end',))
        
        node_count = 0
        way_count = 0
        
        for event, elem in context:
            if elem.tag == 'node':
                node_id = int(elem.get('id'))
                lat = float(elem.get('lat'))
                lon = float(elem.get('lon'))
                self.graph.nodes[node_id] = OSMNode(id=node_id, lat=lat, lon=lon)
                node_count += 1
                # Clear node elements to save memory
                elem.clear()
                
            elif elem.tag == 'way':
                way_id = int(elem.get('id'))
                
                # Collect node references (filter out None refs)
                nd_refs = []
                for nd in elem.findall('nd'):
                    ref = nd.get('ref')
                    if ref is not None:
                        nd_refs.append(int(ref))
                
                # Collect tags
                tags = {tag.get('k'): tag.get('v') for tag in elem.findall('tag') 
                        if tag.get('k') is not None}
                
                # Only keep drivable ways
                highway = tags.get('highway')
                if highway in DRIVABLE_HIGHWAYS:
                    self._way_nodes[way_id] = nd_refs
                    self._way_tags[way_id] = tags
                    way_count += 1
                
                # Clear way element to save memory
                elem.clear()
            
            # Don't clear nd/tag elements - they're children of way and 
            # clearing them would remove them before way processing
        
        logger.info(
            "OSM parsing complete",
            extra={"nodes_parsed": node_count, "drivable_ways": way_count}
        )
    
    def _build_edges(self):
        """Build graph edges from parsed ways."""
        logger.info("Building edges from ways...")
        
        edge_count = 0
        
        for way_id, node_ids in self._way_nodes.items():
            tags = self._way_tags[way_id]
            
            highway_type = tags.get('highway', 'unclassified')
            name = tags.get('name', f'Way {way_id}')
            oneway = tags.get('oneway', 'no') == 'yes'
            
            # Parse max speed
            max_speed_str = tags.get('maxspeed', '')
            max_speed = self._parse_maxspeed(max_speed_str, highway_type)
            
            # Create edges between consecutive nodes
            for i in range(len(node_ids) - 1):
                from_id = node_ids[i]
                to_id = node_ids[i + 1]
                
                # Skip if nodes don't exist (data inconsistency)
                if from_id not in self.graph.nodes or to_id not in self.graph.nodes:
                    continue
                
                from_node = self.graph.nodes[from_id]
                to_node = self.graph.nodes[to_id]
                
                # Calculate length
                length_m = haversine_distance(
                    from_node.lat, from_node.lon,
                    to_node.lat, to_node.lon
                )
                
                # Geometry: just the two endpoints for this segment
                geometry = [(from_node.lat, from_node.lon), (to_node.lat, to_node.lon)]
                
                # Create forward edge
                edge = OSMEdge(
                    from_node=from_id,
                    to_node=to_id,
                    way_id=way_id,
                    length_m=length_m,
                    geometry=geometry,
                    highway_type=highway_type,
                    name=name,
                    oneway=oneway,
                    max_speed_kmh=max_speed
                )
                
                if from_id not in self.graph.adjacency:
                    self.graph.adjacency[from_id] = []
                self.graph.adjacency[from_id].append(edge)
                edge_count += 1
                
                # Create reverse edge if not oneway
                if not oneway:
                    reverse_edge = OSMEdge(
                        from_node=to_id,
                        to_node=from_id,
                        way_id=way_id,
                        length_m=length_m,
                        geometry=list(reversed(geometry)),
                        highway_type=highway_type,
                        name=name,
                        oneway=False,
                        max_speed_kmh=max_speed
                    )
                    
                    if to_id not in self.graph.adjacency:
                        self.graph.adjacency[to_id] = []
                    self.graph.adjacency[to_id].append(reverse_edge)
                    edge_count += 1
        
        self.graph.edge_count = edge_count
        logger.info("Edge building complete", extra={"edge_count": edge_count})
    
    def _build_spatial_index(self):
        """Build parallel arrays for KDTree spatial indexing."""
        logger.info("Building spatial index arrays...")
        
        # Only include nodes that have edges (are part of the graph)
        connected_nodes = set(self.graph.adjacency.keys())
        for edges in self.graph.adjacency.values():
            for edge in edges:
                connected_nodes.add(edge.to_node)
        
        for node_id in connected_nodes:
            if node_id in self.graph.nodes:
                node = self.graph.nodes[node_id]
                self.graph.node_coords.append((node.lat, node.lon))
                self.graph.node_ids.append(node_id)
        
        logger.info(
            "Spatial index built",
            extra={"indexed_nodes": len(self.graph.node_ids)}
        )
    
    def _parse_maxspeed(self, maxspeed_str: str, highway_type: str) -> float:
        """Parse maxspeed tag or return default for highway type."""
        if not maxspeed_str:
            return DEFAULT_SPEEDS.get(highway_type, 30)
        
        # Handle common formats: "50", "50 km/h", "30 mph"
        try:
            maxspeed_str = maxspeed_str.lower().strip()
            if 'mph' in maxspeed_str:
                # Convert mph to km/h
                num = float(maxspeed_str.replace('mph', '').strip())
                return num * 1.60934
            else:
                # Assume km/h
                num = float(maxspeed_str.replace('km/h', '').strip())
                return num
        except (ValueError, AttributeError):
            return DEFAULT_SPEEDS.get(highway_type, 30)


# =============================================================================
# Spatial Index using scipy KDTree (or fallback)
# =============================================================================

class SpatialIndex:
    """
    Fast nearest-neighbor lookup for snapping coordinates to graph nodes.
    Uses scipy KDTree if available, falls back to brute force.
    """
    
    def __init__(self, graph: RoadGraph):
        self.graph = graph
        self._kdtree = None
        self._use_kdtree = False
        
        self._build_index()
    
    def _build_index(self):
        """Build the spatial index."""
        if len(self.graph.node_coords) == 0:
            logger.warning("No nodes to index")
            return
        
        try:
            from scipy.spatial import KDTree
            import numpy as np
            
            # Convert to radians for better distance approximation
            coords_rad = np.radians(self.graph.node_coords)
            self._kdtree = KDTree(coords_rad)
            self._use_kdtree = True
            logger.info("KDTree spatial index built successfully")
            
        except ImportError:
            logger.warning("scipy not available, using brute-force nearest neighbor")
            self._use_kdtree = False
    
    def find_nearest_node(self, lat: float, lon: float) -> Tuple[int, float]:
        """
        Find the nearest graph node to the given coordinates.
        
        Returns:
            (node_id, distance_meters)
        """
        if len(self.graph.node_coords) == 0:
            raise ValueError("Graph has no nodes")
        
        if self._use_kdtree:
            return self._kdtree_nearest(lat, lon)
        else:
            return self._brute_force_nearest(lat, lon)
    
    def _kdtree_nearest(self, lat: float, lon: float) -> Tuple[int, float]:
        """Use KDTree for O(log n) lookup."""
        import numpy as np
        
        query_rad = np.radians([[lat, lon]])
        dist_rad, idx = self._kdtree.query(query_rad, k=1)
        
        node_id = self.graph.node_ids[idx[0]]
        node = self.graph.nodes[node_id]
        
        # Calculate actual distance in meters
        dist_m = haversine_distance(lat, lon, node.lat, node.lon)
        
        return node_id, dist_m
    
    def _brute_force_nearest(self, lat: float, lon: float) -> Tuple[int, float]:
        """Fallback O(n) search."""
        min_dist = float('inf')
        nearest_id = None
        
        for i, (node_lat, node_lon) in enumerate(self.graph.node_coords):
            dist = haversine_distance(lat, lon, node_lat, node_lon)
            if dist < min_dist:
                min_dist = dist
                nearest_id = self.graph.node_ids[i]
        
        return nearest_id, min_dist


# =============================================================================
# Graph Cache (for faster startup)
# =============================================================================

def save_graph(graph: RoadGraph, cache_path: str):
    """Save built graph to pickle for faster subsequent loads."""
    with open(cache_path, 'wb') as f:
        pickle.dump(graph, f)
    logger.info(f"Graph saved to {cache_path}")


def load_graph(cache_path: str) -> Optional[RoadGraph]:
    """Load cached graph if available."""
    cache = Path(cache_path)
    if cache.exists():
        try:
            with open(cache, 'rb') as f:
                graph = pickle.load(f)
            logger.info(f"Graph loaded from cache: {cache_path}")
            return graph
        except Exception as e:
            logger.warning(f"Failed to load cached graph: {e}")
    return None


# =============================================================================
# Module-level graph instance (singleton)
# =============================================================================

_graph_instance: Optional[RoadGraph] = None
_spatial_index: Optional[SpatialIndex] = None


def get_osm_graph() -> RoadGraph:
    """Get the singleton OSM graph instance."""
    global _graph_instance
    if _graph_instance is None:
        raise RuntimeError("OSM graph not initialized. Call init_osm_graph() first.")
    return _graph_instance


def get_spatial_index() -> SpatialIndex:
    """Get the singleton spatial index instance."""
    global _spatial_index
    if _spatial_index is None:
        raise RuntimeError("Spatial index not initialized. Call init_osm_graph() first.")
    return _spatial_index


def init_osm_graph(osm_file_path: str, cache_path: Optional[str] = None) -> Tuple[RoadGraph, SpatialIndex]:
    """
    Initialize the OSM graph from file (or cache).
    Called at startup.
    """
    global _graph_instance, _spatial_index
    
    # Try loading from cache first
    if cache_path:
        _graph_instance = load_graph(cache_path)
    
    # Build from OSM if not cached
    if _graph_instance is None:
        builder = OSMGraphBuilder(osm_file_path)
        _graph_instance = builder.build()
        
        # Save to cache for next time
        if cache_path:
            save_graph(_graph_instance, cache_path)
    
    # Build spatial index
    _spatial_index = SpatialIndex(_graph_instance)
    
    return _graph_instance, _spatial_index


def is_graph_initialized() -> bool:
    """Check if graph is initialized."""
    return _graph_instance is not None
