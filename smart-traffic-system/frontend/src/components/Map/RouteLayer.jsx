import React from "react";
import { Polyline, Marker, Popup, Tooltip } from "react-leaflet";
import { useMap } from "../context/MapContext";
import L from "leaflet";

// (Tùy chọn) Tạo icon cho kẹt xe
const trafficJamIcon = new L.Icon({
  iconUrl: "https://placehold.co/32x32/ff0000/ffffff?text=!", // Icon '!' màu đỏ
  iconSize: [32, 32],
  iconAnchor: [16, 32],
  popupAnchor: [0, -32],
  className: "traffic-jam-icon", // Thêm class để CSS nếu muốn
});

// Helper: Lấy màu theo traffic level (Google Maps style)
const getTrafficColor = (level) => {
  switch (level) {
    case 'low': return '#0F9D58';       // 🟢 Google Green - Thông thoáng
    case 'medium': return '#F4B400';    // 🟡 Google Yellow - Bình thường  
    case 'high': return '#FF6D00';      // 🟠 Google Orange - Đông đúc
    case 'severe': return '#DB4437';    // 🔴 Google Red - Kẹt cứng
    default: return '#4285F4';          // 🔵 Google Blue - Mặc định
  }
};

// Helper: Get traffic label in Vietnamese
const getTrafficLabel = (level) => {
  switch (level) {
    case 'low': return 'Thông thoáng';
    case 'medium': return 'Bình thường';
    case 'high': return 'Đông đúc';
    case 'severe': return 'Kẹt cứng';
    default: return 'Không rõ';
  }
};

// Helper: Format arrival time
const formatTime = (isoString) => {
  if (!isoString) return 'N/A';
  try {
    const date = new Date(isoString);
    return date.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
  } catch {
    return 'N/A';
  }
};

export default function RouteLayer() {
  const { route, trafficJams, routeSegments, alternativeRoute } = useMap();

  return (
    <>
      {/* 1. Vẽ ALTERNATIVE ROUTE (nếu có) - Màu xanh xám */}
      {alternativeRoute && alternativeRoute.segments && (
        <>
          {alternativeRoute.segments.map((segment, index) => (
            <Polyline
              key={`alt-segment-${index}`}
              positions={segment.coordinates}
              color="#9AA0A6"  // Màu xanh xám (không được chọn)
              weight={5}
              opacity={0.8}
              dashArray="8, 8"  // Nét đứt để phân biệt
            >
              <Popup>
                <div>
                  <strong>🚫 {segment.name}</strong><br />
                  <em>(Route không được chọn)</em><br />
                  📊 Traffic: {segment.traffic_level || 'N/A'}<br />
                  🚗 Speed: {segment.predicted_speed?.toFixed(0) || 'N/A'} km/h<br />
                  {segment.current_condition && <><br/>📍 {segment.current_condition}</>}
                </div>
              </Popup>
            </Polyline>
          ))}
        </>
      )}
      
      {/* 2. Vẽ MAIN ROUTE với màu theo traffic level */}
      {routeSegments && routeSegments.length > 0 ? (
        // Nếu có routeSegments (AI mode), vẽ từng segment với màu riêng
        routeSegments.map((segment, index) => (
          <Polyline
            key={`segment-${index}`}
            positions={segment.coordinates}
            pathOptions={{
              color: getTrafficColor(segment.traffic_level),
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
            <Tooltip sticky>
              <span style={{ fontWeight: 'bold' }}>{segment.name}</span>
              <br />
              <span style={{ color: getTrafficColor(segment.traffic_level) }}>●</span> {getTrafficLabel(segment.traffic_level)}
            </Tooltip>
            <Popup>
              <div style={{ minWidth: '200px' }}>
                <h4 style={{ margin: '0 0 8px 0', borderBottom: '1px solid #eee', paddingBottom: '5px' }}>
                  📍 {segment.name}
                </h4>
                <div style={{ display: 'grid', gap: '4px', fontSize: '13px' }}>
                  <div>
                    <strong>Tình trạng:</strong>{' '}
                    <span style={{ 
                      color: getTrafficColor(segment.traffic_level),
                      fontWeight: 'bold'
                    }}>
                      {getTrafficLabel(segment.traffic_level)}
                    </span>
                  </div>
                  <div>
                    <strong>🚗 Tốc độ dự đoán:</strong> {segment.predicted_speed?.toFixed(0) || 'N/A'} km/h
                  </div>
                  <div>
                    <strong>⚡ Tốc độ tối đa:</strong> {segment.max_speed?.toFixed(0) || 'N/A'} km/h
                  </div>
                  <div>
                    <strong>📏 Khoảng cách:</strong> {segment.distance_km?.toFixed(2) || '0'} km
                  </div>
                  {segment.arrival_time && (
                    <div>
                      <strong>⏰ Đến lúc:</strong> {formatTime(segment.arrival_time)}
                    </div>
                  )}
                  {segment.has_incident && (
                    <div style={{ color: '#DB4437', marginTop: '5px' }}>
                      ⚠️ Có sự cố trên đoạn này
                    </div>
                  )}
                  <div style={{ 
                    marginTop: '8px', 
                    paddingTop: '8px', 
                    borderTop: '1px solid #eee',
                    fontSize: '11px',
                    color: '#666'
                  }}>
                    ID: {segment.segment_id || 'N/A'}
                  </div>
                </div>
              </div>
            </Popup>
          </Polyline>
        ))
      ) : (
        // Fallback: Nếu không có segments, vẽ route thông thường
        route.length > 0 && (
          <Polyline 
            positions={route} 
            pathOptions={{ color: '#4285F4', weight: 6, opacity: 0.8 }} 
          />
        )
      )}

      {/* 2. Vẽ các điểm kẹt xe */}
      {trafficJams.map((jam, index) => (
        <Marker
          key={`jam-${index}`}
          position={jam.position}
          icon={trafficJamIcon}
        >
          <Popup>
            <b>⚠️ Kẹt xe!</b>
            <br />
            {jam.description}
          </Popup>
        </Marker>
      ))}
    </>
  );
}
