/**
 * Decode polyline từ OSRM (Google Polyline Encoding)
 * Algorithm: https://developers.google.com/maps/documentation/utilities/polylinealgorithm
 */
const decodePolyline = (str, precision = 5) => {
  let index = 0;
  let lat = 0;
  let lng = 0;
  const coordinates = [];
  let shift = 0;
  let result = 0;
  let byte = null;
  let latitude_change;
  let longitude_change;
  const factor = Math.pow(10, precision);

  while (index < str.length) {
    byte = null;
    shift = 0;
    result = 0;

    do {
      byte = str.charCodeAt(index++) - 63;
      result |= (byte & 0x1f) << shift;
      shift += 5;
    } while (byte >= 0x20);

    latitude_change = result & 1 ? ~(result >> 1) : result >> 1;
    shift = result = 0;

    do {
      byte = str.charCodeAt(index++) - 63;
      result |= (byte & 0x1f) << shift;
      shift += 5;
    } while (byte >= 0x20);

    longitude_change = result & 1 ? ~(result >> 1) : result >> 1;
    lat += latitude_change;
    lng += longitude_change;

    coordinates.push([lat / factor, lng / factor]);
  }

  return coordinates;
};

/**
 * Chuyển đổi maneuver type sang tiếng Việt
 */
const translateManeuver = (type, modifier) => {
  const maneuvers = {
    'turn': {
      'left': '🔄 Rẽ trái',
      'right': '🔄 Rẽ phải',
      'slight left': '↖️ Rẽ trái nhẹ',
      'slight right': '↗️ Rẽ phải nhẹ',
      'sharp left': '↩️ Rẽ trái gắt',
      'sharp right': '↪️ Rẽ phải gắt',
    },
    'depart': '🚀 Xuất phát',
    'arrive': '🏁 Đến nơi',
    'merge': '🔀 Nhập làn',
    'roundabout': '🔃 Vào vòng xoay',
    'rotary': '🔃 Vào đảo',
    'continue': '➡️ Tiếp tục đi thẳng',
    'new name': '📍 Đường đổi tên',
  };

  if (maneuvers[type]) {
    if (typeof maneuvers[type] === 'object') {
      return maneuvers[type][modifier] || `🔄 ${type} ${modifier}`;
    }
    return maneuvers[type];
  }
  return `➡️ ${type}`;
};

/**
 * Gọi OSRM API để lấy đường đi thực tế + hướng dẫn chi tiết
 * @param {Array} start - [lat, lng] điểm xuất phát
 * @param {Array} end - [lat, lng] điểm đích
 * @param {Array} routeSegments - Segments từ backend với traffic levels (optional)
 * @returns {Object} - Dữ liệu route với geometry thực tế và turn-by-turn directions
 */
export const fetchRouteFromAPI = async (start, end, routeSegments = null) => {
  console.log("🚗 Đang tìm đường từ:", start, "đến:", end);

  try {
    // OSRM API - Thêm steps=true để lấy hướng dẫn chi tiết
    const osrmUrl = `https://router.project-osrm.org/route/v1/driving/${start[1]},${start[0]};${end[1]},${end[0]}?overview=full&geometries=polyline&steps=true`;
    
    const response = await fetch(osrmUrl);
    const data = await response.json();

    if (data.code === 'Ok' && data.routes && data.routes.length > 0) {
      const route = data.routes[0];
      
      // Decode polyline để có tọa độ chi tiết
      const routeGeometry = decodePolyline(route.geometry);
      
      // Lấy turn-by-turn directions
      const directions = [];
      let stepNumber = 1;
      
      route.legs.forEach(leg => {
        leg.steps.forEach(step => {
          if (step.maneuver) {
            const maneuver = step.maneuver;
            const instruction = translateManeuver(maneuver.type, maneuver.modifier);
            const streetName = step.name || 'đường không tên';
            const distance = (step.distance / 1000).toFixed(2); // km
            const duration = Math.round(step.duration / 60); // phút
            
            directions.push({
              step: stepNumber++,
              instruction: instruction,
              street: streetName,
              distance: distance,
              duration: duration,
              location: maneuver.location, // [lon, lat]
            });
          }
        });
      });
      
      console.log('✅ Tìm thấy đường đi với', routeGeometry.length, 'điểm và', directions.length, 'bước hướng dẫn');
      
      // 🎨 Xử lý route segments với traffic levels từ backend
      // Nếu có routeSegments từ backend, parse line_coordinates
      let segmentsWithGeometry = [];
      if (routeSegments && Array.isArray(routeSegments)) {
        segmentsWithGeometry = routeSegments.map(seg => {
          // Parse line_coordinates từ backend (GeoJSON LineString)
          let coordinates = [];
          if (seg.line_coordinates && Array.isArray(seg.line_coordinates)) {
            // Backend trả về [lon, lat], cần chuyển thành [lat, lon] cho Leaflet
            coordinates = seg.line_coordinates.map(coord => [coord[1], coord[0]]);
          } else if (seg.start_coordinates && seg.end_coordinates) {
            // Fallback: nếu chỉ có start/end, tạo đường thẳng
            coordinates = [
              [seg.start_coordinates[1], seg.start_coordinates[0]],
              [seg.end_coordinates[1], seg.end_coordinates[0]]
            ];
          }
          
          return {
            segment_id: seg.segment_id,
            name: seg.name,
            coordinates: coordinates,
            traffic_level: seg.traffic_level || 'medium', // low, medium, high
            congestion_probability: seg.congestion_probability || 0.3,
            has_incident: seg.has_incident || false
          };
        }).filter(seg => seg.coordinates.length > 0); // Chỉ lấy segments có tọa độ
      }

      return {
        route_geometry: routeGeometry,
        traffic_jams: [], // Không dùng traffic jams nữa
        directions: directions, // ⭐ Hướng dẫn chi tiết từ OSRM
        route_segments: segmentsWithGeometry, // 🎨 Segments với traffic levels
        summary: `Tổng quãng đường: ${(route.distance / 1000).toFixed(1)} km. Thời gian dự kiến: ${Math.round(route.duration / 60)} phút.`,
        distance: route.distance,
        duration: route.duration,
      };
    } else {
      throw new Error('OSRM không tìm thấy đường đi');
    }
  } catch (error) {
    console.error('❌ Lỗi khi gọi OSRM API:', error);
    
    // Fallback: Nếu OSRM lỗi, vẽ đường thẳng đơn giản
    console.warn('⚠️ Đang sử dụng đường thẳng thay thế');
    return {
      route_geometry: [start, end],
      traffic_jams: [],
      directions: [],
      route_segments: routeSegments || [], // Vẫn trả về segments nếu có
      summary: "Không thể tính toán đường đi chính xác",
    };
  }
};
