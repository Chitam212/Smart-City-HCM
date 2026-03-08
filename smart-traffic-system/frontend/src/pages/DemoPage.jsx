import React, { useState } from 'react';
import { MapContainer, TileLayer, Marker, Popup, Polyline, Tooltip, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { findNearestSegment, findOptimalRoute, findRouteByCoordinates } from '../services/routingAPI';

// Fix Leaflet default marker icon
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.7.1/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.7.1/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.7.1/dist/images/marker-shadow.png',
});

// Component để fit bounds khi có route mới
function FitBounds({ route }) {
  const map = useMap();
  
  React.useEffect(() => {
    if (route && route.length > 0) {
      const bounds = L.latLngBounds(route);
      map.fitBounds(bounds, { padding: [50, 50] });
    }
  }, [route, map]);
  
  return null;
}

const DemoPage = () => {
  const [loading, setLoading] = useState(false);
  const [routeInfo, setRouteInfo] = useState('');
  const [route, setRoute] = useState([]);
  const [routeGeometry, setRouteGeometry] = useState([]);  // NEW: route_geometry from backend
  const [segments, setSegments] = useState([]);
  const [error, setError] = useState(null);
  const [showDebugLabels, setShowDebugLabels] = useState(false);  // Debug toggle
  
  // 🎯 Tọa độ demo cố định
  const DEMO_COORDS = {
    origin: {
      id: 'demo_benthanhmarket',
      name: 'Chợ Bến Thành',
      lat: 10.7722,
      lon: 106.6980
    },
    destination: {
      id: 'demo_bitexco',
      name: 'Tòa nhà Bitexco',
      lat: 10.7770,
      lon: 106.7040
    }
  };

  const handleFindDemoRoute = async () => {
    setLoading(true);
    setRouteInfo('Đang tìm đường tối ưu với A*-OSM routing...');
    setRoute([]);
    setRouteGeometry([]);
    setSegments([]);
    setError(null);

    try {
      console.log('🚀 A*-OSM: Finding route using real coordinates...');
      
      // ✅ NEW: Send lat/lon directly to A*-OSM backend (no segment lookup)
      const routeData = await findRouteByCoordinates(
        DEMO_COORDS.origin.lat,
        DEMO_COORDS.origin.lon,
        DEMO_COORDS.destination.lat,
        DEMO_COORDS.destination.lon
      );
      
      // Log request_id for debugging
      if (routeData.request_id) {
        console.log(`🔍 [Request ID: ${routeData.request_id}] Route calculation`);
      }
      
      // Handle no-route response gracefully (Task C requirement)
      if (!routeData.route) {
        const reason = routeData.reason || 'no_path';
        console.warn(`⚠️ No route found: ${reason}`);
        
        if (reason === 'no_path') {
          setError('Không tìm được đường đi giữa 2 điểm này.');
        } else if (reason === 'invalid_segment') {
          setError('Segment không hợp lệ. Vui lòng thử lại.');
        } else {
          setError(`Lỗi tìm đường: ${reason}`);
        }
        setRouteInfo('');
        return;
      }
      
      console.log('✅ Route received from backend:', routeData.route);
      
      // ======================================================================
      // Step 3: Use route_geometry directly from backend (coords already in Leaflet order)
      // ======================================================================
      const geometry = routeData.route.route_geometry || [];
      console.log(`📐 route_geometry contains ${geometry.length} segments`);
      
      // Collect all coordinates for FitBounds
      const allCoordinates = [];
      geometry.forEach(g => {
        if (g.coords && g.coords.length > 0) {
          allCoordinates.push(...g.coords);
        }
      });
      
      // Build segments list for step display (using same order as route_geometry)
      const segmentsList = routeData.route.segments.map((segment, idx) => {
        const geo = geometry[idx] || {};
        return {
          segment_id: segment.segment_id,
          name: segment.name || segment.segment_id,
          traffic_level: geo.traffic_level || segment.predicted_traffic_level || 'medium',
          predicted_speed: geo.predicted_speed || segment.predicted_speed || segment.max_speed || 40,
          congestion_probability: geo.congestion_probability || segment.congestion_probability || 0.3,
          max_speed: segment.max_speed || 50,
          distance_km: segment.distance_km || 0,
          duration_minutes: segment.predicted_speed 
            ? ((segment.distance_km / segment.predicted_speed) * 60) 
            : 0,
          arrival_time: segment.arrival_time,
          has_incident: segment.has_incident || false
        };
      });
      
      setRoute(allCoordinates);
      setRouteGeometry(geometry);  // Store route_geometry for polyline rendering
      setSegments(segmentsList);
      
      const summary = `
        📍 ${DEMO_COORDS.origin.name} → ${DEMO_COORDS.destination.name}
        📏 ${routeData.route.total_distance.toFixed(2)} km
        ⏱️ ${Math.round(routeData.route.total_duration)} phút
        🗺️ ${geometry.length} segments with geometry
        🤖 AI Routing (Backend Only)
      `;
      setRouteInfo(summary);
      
      console.log('🎉 Demo route displayed (via backend API)!');
      
    } catch (err) {
      console.error('❌ Error:', err);
      setError(err.message);
      setRouteInfo('');
    } finally {
      setLoading(false);
    }
  };

  // Màu cho từng traffic level (Google Maps style)
  const getTrafficColor = (level) => {
    switch (level) {
      case 'low': return '#0F9D58';       // 🟢 Google Green
      case 'medium': return '#F4B400';    // 🟡 Google Yellow
      case 'high': return '#FF6D00';      // 🟠 Google Orange
      case 'severe': return '#DB4437';    // 🔴 Google Red
      default: return '#4285F4';          // 🔵 Google Blue
    }
  };

  // Get traffic label
  const getTrafficLabel = (level) => {
    switch (level) {
      case 'low': return 'Thông thoáng';
      case 'medium': return 'Bình thường';
      case 'high': return 'Đông đúc';
      case 'severe': return 'Kẹt cứng';
      default: return 'Không rõ';
    }
  };

  return (
    <div style={{ height: '100vh', display: 'flex', flexDirection: 'column' }}>
      {/* Header */}
      <div style={{
        padding: '20px',
        backgroundColor: '#2c3e50',
        color: 'white',
        textAlign: 'center'
      }}>
        <h1>🎯 DEMO: AI Predictive Routing</h1>
        <h3>Chợ Bến Thành → Tòa nhà Bitexco</h3>
        <p style={{ fontSize: '14px', opacity: 0.8 }}>
          All routing via Backend API - No external OSRM bypass
        </p>
      </div>

      {/* Control Panel */}
      <div style={{
        padding: '15px',
        backgroundColor: '#ecf0f1',
        borderBottom: '2px solid #bdc3c7',
        display: 'flex',
        justifyContent: 'center',
        gap: '20px',
        alignItems: 'center',
        flexWrap: 'wrap'
      }}>
        <button
          onClick={handleFindDemoRoute}
          disabled={loading}
          style={{
            padding: '12px 30px',
            fontSize: '16px',
            fontWeight: 'bold',
            backgroundColor: loading ? '#95a5a6' : '#3498db',
            color: 'white',
            border: 'none',
            borderRadius: '5px',
            cursor: loading ? 'not-allowed' : 'pointer',
            boxShadow: '0 2px 5px rgba(0,0,0,0.2)'
          }}
        >
          {loading ? '⏳ Đang tìm đường...' : '🚀 Tìm Đường Tối Ưu'}
        </button>
        
        {/* Debug toggle */}
        <label style={{ display: 'flex', alignItems: 'center', gap: '5px', cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={showDebugLabels}
            onChange={(e) => setShowDebugLabels(e.target.checked)}
          />
          <span style={{ fontSize: '14px' }}>🔍 Debug: Show Segment IDs</span>
        </label>
        
        {/* Error display */}
        {error && (
          <div style={{
            padding: '10px 20px',
            backgroundColor: '#e74c3c',
            color: 'white',
            borderRadius: '5px',
            minWidth: '300px',
            textAlign: 'center'
          }}>
            ❌ {error}
          </div>
        )}
        
        {/* Route info display */}
        {routeInfo && !error && (
          <div style={{
            padding: '10px 20px',
            backgroundColor: 'white',
            borderRadius: '5px',
            minWidth: '300px',
            whiteSpace: 'pre-line',
            fontFamily: 'monospace',
            fontSize: '14px'
          }}>
            {routeInfo}
          </div>
        )}
        
        {!routeInfo && !error && (
          <div style={{
            padding: '10px 20px',
            backgroundColor: 'white',
            borderRadius: '5px',
            minWidth: '300px',
            fontFamily: 'monospace',
            fontSize: '14px'
          }}>
            👈 Nhấn nút để xem AI routing
          </div>
        )}
      </div>

      {/* Map */}
      <div style={{ flex: 1, position: 'relative' }}>
        <MapContainer
          center={[10.7746, 106.7010]}
          zoom={15}
          style={{ height: '100%', width: '100%' }}
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          
          {/* Markers */}
          <Marker position={[DEMO_COORDS.origin.lat, DEMO_COORDS.origin.lon]}>
            <Popup>
              <strong>🏁 Điểm đầu</strong><br />
              {DEMO_COORDS.origin.name}
            </Popup>
          </Marker>
          
          <Marker position={[DEMO_COORDS.destination.lat, DEMO_COORDS.destination.lon]}>
            <Popup>
              <strong>🎯 Điểm cuối</strong><br />
              {DEMO_COORDS.destination.name}
            </Popup>
          </Marker>
          
          {/* Route Polylines from route_geometry (coords already in Leaflet [lat, lon] order) */}
          {routeGeometry.map((geo, index) => (
            <Polyline
              key={`route-${geo.segment_id}-${index}`}
              positions={geo.coords}
              pathOptions={{
                color: getTrafficColor(geo.traffic_level),
                weight: 7,
                opacity: 0.85,
                lineCap: 'round',
                lineJoin: 'round'
              }}
              eventHandlers={{
                mouseover: (e) => {
                  e.target.setStyle({ weight: 10, opacity: 1 });
                },
                mouseout: (e) => {
                  e.target.setStyle({ weight: 7, opacity: 0.85 });
                }
              }}
            >
              {/* Debug tooltip showing segment_id */}
              {showDebugLabels && (
                <Tooltip permanent direction="center" className="segment-label">
                  {geo.segment_id}
                </Tooltip>
              )}
              <Popup>
                <div style={{ minWidth: '200px' }}>
                  <h4 style={{ margin: '0 0 8px 0', borderBottom: '1px solid #eee', paddingBottom: '5px' }}>
                    📍 {geo.road_name}
                  </h4>
                  <div style={{ display: 'grid', gap: '4px', fontSize: '13px' }}>
                    <div>
                      <strong>Tình trạng:</strong>{' '}
                      <span style={{ color: getTrafficColor(geo.traffic_level), fontWeight: 'bold' }}>
                        {getTrafficLabel(geo.traffic_level)}
                      </span>
                    </div>
                    <div><strong>🚗 Tốc độ AI:</strong> {(geo.predicted_speed || 0).toFixed(0)} km/h</div>
                    <div><strong>📊 Xác suất tắc:</strong> {((geo.congestion_probability || 0) * 100).toFixed(0)}%</div>
                    <div><strong>📐 Điểm tọa độ:</strong> {geo.coords?.length || 0} points</div>
                    <div style={{ marginTop: '5px', fontSize: '11px', color: '#666', fontFamily: 'monospace' }}>
                      ID: {geo.segment_id}
                    </div>
                    <div style={{ fontSize: '11px', color: '#999' }}>
                      Step #{index + 1} of {routeGeometry.length}
                    </div>
                  </div>
                </div>
              </Popup>
            </Polyline>
          ))}
          
          <FitBounds route={route} />
        </MapContainer>
      </div>

      {/* Legend */}
      <div style={{
        position: 'absolute',
        bottom: '20px',
        right: '20px',
        backgroundColor: 'white',
        padding: '15px',
        borderRadius: '8px',
        boxShadow: '0 2px 10px rgba(0,0,0,0.3)',
        zIndex: 1000
      }}>
        <h4 style={{ margin: '0 0 10px 0' }}>Mức độ tắc đường:</h4>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '5px' }}>
          <div><span style={{ color: '#00ff00', fontWeight: 'bold' }}>●</span> Thông thoáng</div>
          <div><span style={{ color: '#ffff00', fontWeight: 'bold' }}>●</span> Bình thường</div>
          <div><span style={{ color: '#ff9900', fontWeight: 'bold' }}>●</span> Đông đúc</div>
          <div><span style={{ color: '#ff0000', fontWeight: 'bold' }}>●</span> Kẹt cứng</div>
        </div>
      </div>
    </div>
  );
};

export default DemoPage;
