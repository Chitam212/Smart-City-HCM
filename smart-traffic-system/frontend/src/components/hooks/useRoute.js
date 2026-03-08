import { useMap } from "../context/MapContext";
import { findRouteByCoordinates } from "../../services/routingAPI";

/**
 * useRoute Hook - Routes all requests through backend API
 * ✅ A*-OSM: Send coordinates directly (no segment lookup)
 */
export const useRoute = () => {
  const { setIsLoading, setRoute, setTrafficJams, setRouteInfo, setDirections, setRouteSegments, setAlternativeRoute } = useMap();

  const findRoute = async (start, end) => {
    if (!start || !end) {
      alert("Vui lòng chọn điểm đi và điểm đến.");
      return;
    }

    setIsLoading(true);
    setRoute([]);
    setTrafficJams([]);
    setDirections([]);
    setRouteSegments([]);
    setAlternativeRoute(null);
    setRouteInfo("Đang tìm đường với A*-OSM routing...");

    try {
      // ✅ NEW: Send lat/lon directly to A*-OSM backend (no segment lookup)
      console.log("🚀 A*-OSM: Finding route using real coordinates...");
      console.log(`📍 Start: [${start[0]}, ${start[1]}]`);
      console.log(`📍 End: [${end[0]}, ${end[1]}]`);
      
      // Step 1: Find route using coordinates (start = [lat, lon])
      const routeData = await findRouteByCoordinates(
        start[0],  // origin_lat
        start[1],  // origin_lon
        end[0],    // destination_lat
        end[1]     // destination_lon
      );
      
      // Log request_id for debugging
      if (routeData.request_id) {
        console.log(`🔍 [Request ID: ${routeData.request_id}] Route calculation`);
      }

      // Handle no-route response gracefully (Task C requirement)
      if (!routeData.route) {
        const reason = routeData.reason || 'no_path';
        console.warn(`⚠️ No route found: ${reason}`);
        
        // Show friendly message instead of crash
        if (reason === 'no_path') {
          setRouteInfo("❌ Không tìm được đường đi giữa 2 điểm này. Vui lòng thử điểm khác.");
        } else if (reason === 'invalid_segment') {
          setRouteInfo("❌ Segment không hợp lệ. Vui lòng chọn lại điểm đi/đến.");
        } else {
          setRouteInfo(`❌ Lỗi tìm đường: ${reason}`);
        }
        return;
      }

      console.log("✅ Route received from backend:", routeData.route);

      // ======================================================================
      // Step 3: Use route_geometry directly from backend (coords in Leaflet order)
      // ======================================================================
      const geometry = routeData.route.route_geometry || [];
      console.log(`📐 route_geometry contains ${geometry.length} segments`);

      const routeSegments = [];
      const trafficJams = [];
      const directions = [];
      const allCoordinates = [];

      // Process route_geometry for polylines
      geometry.forEach((geo, index) => {
        const segment = routeData.route.segments[index] || {};
        
        // coords are already in Leaflet [lat, lon] order from backend
        const leafletCoords = geo.coords || [];
        allCoordinates.push(...leafletCoords);

        routeSegments.push({
          segment_id: geo.segment_id,
          name: geo.road_name || segment.name || geo.segment_id,
          traffic_level: geo.traffic_level || 'medium',
          predicted_speed: geo.predicted_speed || segment.predicted_speed || segment.max_speed || 40,
          congestion_probability: geo.congestion_probability || 0.3,
          max_speed: segment.max_speed || 50,
          distance_km: segment.distance_km || 0,
          arrival_time: segment.arrival_time,
          has_incident: segment.has_incident || false,
          coordinates: leafletCoords  // Already in [lat, lon] format
        });

        directions.push({
          step: index + 1,
          instruction: `${index === 0 ? 'Bắt đầu từ' : 'Tiếp tục qua'} ${geo.road_name || segment.name || geo.segment_id}`,
          street: geo.road_name || segment.name || geo.segment_id,
          distance: `${(segment.distance_km || 0).toFixed(2)} km`,
          duration: segment.predicted_speed 
            ? `${((segment.distance_km / segment.predicted_speed) * 60).toFixed(0)} phút`
            : 'N/A'
        });

        // Add traffic jam markers for high/severe traffic
        const trafficLevel = geo.traffic_level || 'medium';
        if (trafficLevel === 'high' || trafficLevel === 'severe') {
          const midpoint = leafletCoords[Math.floor(leafletCoords.length / 2)] || leafletCoords[0];
          if (midpoint) {
            trafficJams.push({
              position: midpoint,
              severity: trafficLevel,
              description: `${geo.road_name}: ${trafficLevel === 'high' ? 'Đông đúc' : 'Kẹt cứng'} (${(geo.predicted_speed || 0).toFixed(0)} km/h)`
            });
          }
        }
      });

      // Calculate summary
      const totalDistance = routeData.route.total_distance || 0;
      const totalDuration = routeData.route.total_duration || 0;
      const summary = `📏 ${totalDistance.toFixed(2)} km - ⏱️ ${Math.round(totalDuration)} phút (🤖 AI Routing)`;

      // Update state
      setRoute(allCoordinates);
      setRouteSegments(routeSegments);
      setTrafficJams(trafficJams);
      setDirections(directions);
      setRouteInfo(summary);

      console.log("✅ Route displayed successfully");

    } catch (error) {
      console.error("❌ Routing error:", error);
      
      // Show user-friendly error message
      if (error.message.includes('422')) {
        setRouteInfo("❌ Dữ liệu không hợp lệ. Vui lòng kiểm tra lại điểm đi/đến.");
      } else if (error.message.includes('network') || error.message.includes('fetch')) {
        setRouteInfo("❌ Lỗi kết nối. Vui lòng kiểm tra backend server.");
      } else {
        setRouteInfo(`❌ Lỗi: ${error.message}`);
      }
    } finally {
      setIsLoading(false);
    }
  };

  return { findRoute };
};
