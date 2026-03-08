/**
 * Backend Routing API Service
 * Task C: All routing via backend API only (no OSRM bypass)
 * Logs request_id to console for debugging
 */

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

/**
 * Extract and log request_id from response headers
 */
const extractRequestId = (response) => {
  const requestId = response.headers.get('X-Request-ID');
  if (requestId) {
    console.log(`🔍 [Request ID: ${requestId}]`);
  }
  return requestId;
};

/**
 * Tìm nearest segment từ tọa độ
 */
export const findNearestSegment = async (lat, lon) => {
  try {
    const response = await fetch(
      `${API_BASE_URL}/api/v1/routing/find-nearest-segment?lat=${lat}&lon=${lon}`
    );
    
    const requestId = extractRequestId(response);
    
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || `HTTP error! status: ${response.status}`);
    }
    
    const data = await response.json();
    return { ...data, request_id: requestId };
  } catch (error) {
    console.error('❌ Error finding nearest segment:', error);
    throw error;
  }
};

/**
 * 🆕 A*-OSM Routing: Send lat/lon coordinates directly
 * For ROUTING_ENGINE=A_STAR_OSM mode
 */
export const findRouteByCoordinates = async (originLat, originLon, destLat, destLon, departureTime = null) => {
  try {
    // Validate input
    if (!originLat || !originLon || !destLat || !destLon) {
      return {
        success: false,
        route: null,
        reason: 'invalid_coordinates',
        message: 'Origin and destination coordinates are required'
      };
    }

    const requestBody = {
      origin_lat: originLat,
      origin_lon: originLon,
      destination_lat: destLat,
      destination_lon: destLon,
      mode: 'optimal'
    };
    
    if (departureTime) {
      requestBody.departure_time = departureTime;
    }
    
    const response = await fetch(
      `${API_BASE_URL}/api/v1/routing/find-route`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestBody)
      }
    );
    
    const requestId = extractRequestId(response);
    
    // Handle 400 error (wrong input mode)
    if (response.status === 400) {
      const errorData = await response.json().catch(() => ({}));
      console.error(`❌ Bad Request (400):`, errorData);
      return {
        success: false,
        route: null,
        reason: 'bad_request',
        message: errorData.detail || 'Invalid request format',
        request_id: requestId
      };
    }
    
    // Handle validation errors (422)
    if (response.status === 422) {
      const errorData = await response.json().catch(() => ({}));
      console.warn(`⚠️ Validation error (422):`, errorData);
      return {
        success: false,
        route: null,
        reason: 'invalid_input',
        message: errorData.detail || 'Invalid input',
        request_id: requestId
      };
    }
    
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || `HTTP error! status: ${response.status}`);
    }
    
    const data = await response.json();
    
    // Handle no-route response
    if (!data.route && data.reason) {
      console.warn(`⚠️ No route found: ${data.reason}`);
      return {
        success: false,
        route: null,
        reason: data.reason,
        message: data.message || `No route: ${data.reason}`,
        request_id: requestId
      };
    }
    
    return { ...data, success: true, request_id: requestId };
  } catch (error) {
    console.error('❌ Error finding route by coordinates:', error);
    throw error;
  }
};

/**
 * 📦 LEGACY: Tìm đường đi tối ưu với segment IDs
 * Only for legacy/demo mode - not for A*-OSM routing
 */
export const findOptimalRoute = async (originSegmentId, destinationSegmentId, departureTime = null) => {
  try {
    // Validate input (422 error prevention)
    if (!originSegmentId || !destinationSegmentId) {
      return {
        success: false,
        route: null,
        reason: 'invalid_segment',
        message: 'Origin and destination segment IDs are required'
      };
    }

    const requestBody = {
      origin: originSegmentId,
      destination: destinationSegmentId,
      mode: 'optimal',
      use_legacy_segments: true  // Flag để backend biết đây là legacy request
    };
    
    if (departureTime) {
      requestBody.departure_time = departureTime;
    }
    
    const response = await fetch(
      `${API_BASE_URL}/api/v1/routing/find-route`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestBody)
      }
    );
    
    const requestId = extractRequestId(response);
    
    // Handle validation errors (422)
    if (response.status === 422) {
      const errorData = await response.json().catch(() => ({}));
      console.warn(`⚠️ Validation error (422):`, errorData);
      return {
        success: false,
        route: null,
        reason: 'invalid_input',
        message: errorData.detail || 'Invalid input',
        request_id: requestId
      };
    }
    
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || `HTTP error! status: ${response.status}`);
    }
    
    const data = await response.json();
    
    // Handle no-route response (Task B + C)
    // Backend returns 200 with route=null and reason field
    if (!data.route && data.reason) {
      console.warn(`⚠️ No route found: ${data.reason}`);
      return {
        success: false,
        route: null,
        reason: data.reason,
        message: data.message || `No route: ${data.reason}`,
        request_id: requestId
      };
    }
    
    return { ...data, success: true, request_id: requestId };
  } catch (error) {
    console.error('❌ Error finding route:', error);
    throw error;
  }
};

/**
 * Lấy danh sách tất cả segments
 */
export const getAllSegments = async () => {
  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/routing/segments`);
    
    extractRequestId(response);
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    
    const data = await response.json();
    return data.segments || [];
  } catch (error) {
    console.error('❌ Error fetching segments:', error);
    throw error;
  }
};
