import { formatCoords } from "./formatter";

const NOMINATIM_API = "https://nominatim.openstreetmap.org";

/**
 * ✅ MỞ RỘNG: Cho phép TẤT CẢ các quận/huyện ở TP.HCM
 */
const HCMC_DISTRICTS = [
  'Quận 1', 'District 1',
  'Quận 2', 'District 2',
  'Quận 3', 'District 3',
  'Quận 4', 'District 4',
  'Quận 5', 'District 5',
  'Quận 6', 'District 6',
  'Quận 7', 'District 7',
  'Quận 8', 'District 8',
  'Quận 9', 'District 9',
  'Quận 10', 'District 10',
  'Quận 11', 'District 11',
  'Quận 12', 'District 12',
  'Bình Thạnh', 'Binh Thanh',
  'Gò Vấp', 'Go Vap',
  'Phú Nhuận', 'Phu Nhuan',
  'Tân Bình', 'Tan Binh',
  'Tân Phú', 'Tan Phu',
  'Bình Tân', 'Binh Tan',
  'Thủ Đức', 'Thu Duc', 'Thành phố Thủ Đức',
  'Nhà Bè', 'Nha Be',
  'Cần Giờ', 'Can Gio',
  'Hóc Môn', 'Hoc Mon',
  'Bình Chánh', 'Binh Chanh',
  'Củ Chi', 'Cu Chi'
];

/**
 * ✅ Kiểm tra có thuộc TP.HCM không (dựa trên tọa độ)
 * TP.HCM: lat ~10.6-11.2, lon ~106.4-107.0
 */
const isInHCMC = (lat, lon) => {
  return lat >= 10.6 && lat <= 11.2 && lon >= 106.4 && lon <= 107.0;
};

/**
 * ✅ Tính điểm ưu tiên - CÔNG BẰNG cho tất cả quận TP.HCM
 * @param {object} item Kết quả từ Nominatim
 * @returns {number} Điểm ưu tiên (cao hơn = ưu tiên hơn)
 */
const calculatePriorityScore = (item) => {
  const lat = parseFloat(item.lat);
  const lon = parseFloat(item.lon);
  const displayName = item.display_name || '';
  
  let score = 0;
  
  // ✅ Ưu tiên: Tọa độ trong TP.HCM
  if (isInHCMC(lat, lon)) {
    score += 500; // Điểm cao cho TP.HCM
  } else {
    score -= 300; // Phạt nếu ngoài TP.HCM
  }
  
  // ✅ Thưởng nhẹ cho các quận trung tâm (không quá nhiều)
  const centralDistricts = ['Quận 1', 'District 1', 'Quận 3', 'District 3', 
                            'Bình Thạnh', 'Binh Thanh', 'Phú Nhuận', 'Phu Nhuan', 
                            'Tân Bình', 'Tan Binh'];
  if (centralDistricts.some(d => displayName.includes(d))) {
    score += 100; // Thưởng nhẹ cho các quận trung tâm
  }
  
  // ✅ Kiểm tra có thuộc các quận/huyện của TP.HCM
  const isHCMCDistrict = HCMC_DISTRICTS.some(district => displayName.includes(district));
  if (isHCMCDistrict) {
    score += 50; // Thưởng cho các quận hợp lệ
  }
  
  // ✅ Khoảng cách từ trung tâm TP.HCM (Nhà Thờ Đức Bà: 10.7769, 106.7009)
  const centerLat = 10.7769;
  const centerLon = 106.7009;
  const distance = Math.sqrt(
    Math.pow(lat - centerLat, 2) + Math.pow(lon - centerLon, 2)
  );
  
  // ✅ Càng gần trung tâm = điểm cao hơn (nhưng không ảnh hưởng quá nhiều)
  score += Math.max(0, 50 - distance * 50);
  
  return score;
};

/**
 * ✅ Làm sạch display_name - Bỏ "Thành phố Thủ Đức"
 * @param {string} displayName Tên địa chỉ gốc
 * @returns {string} Tên địa chỉ đã làm sạch
 */
const cleanDisplayName = (displayName) => {
  if (!displayName) return displayName;
  
  // Bỏ "Thành phố Thủ Đức" và các biến thể
  return displayName
    .replace(/,?\s*Thành phố Thủ Đức\s*,?/gi, '')
    .replace(/,?\s*Thu Duc City\s*,?/gi, '')
    .replace(/\s*,\s*,\s*/g, ', ') // Loại bỏ dấu phẩy kép
    .replace(/^,\s*/, '') // Loại bỏ dấu phẩy đầu
    .replace(/\s*,\s*$/, '') // Loại bỏ dấu phẩy cuối
    .trim();
};

/**
 * ✅ Lấy gợi ý địa chỉ - MỞ RỘNG CHO TOÀN TP.HCM
 * @param {string} query Chuỗi người dùng nhập
 * @returns {Array} Mảng các địa điểm gợi ý (đã sắp xếp theo độ ưu tiên)
 */
export const fetchSuggestions = async (query) => {
  if (!query || query.length < 3) {
    return []; // Không tìm nếu query quá ngắn
  }

  // ✅ Chỉ thêm "Ho Chi Minh City", KHÔNG ép "Quận 1"
  const searchQuery = query.includes('Quận') || query.includes('District')
    ? `${query}, Ho Chi Minh City` 
    : `${query}, Ho Chi Minh City`;

  // ✅ Mở rộng viewbox cho toàn TP.HCM
  const params = new URLSearchParams({
    q: searchQuery,
    format: 'json',
    addressdetails: '1',
    limit: '20', // Tăng lên để có nhiều kết quả hơn
    countrycodes: 'vn',
    bounded: '0',
    viewbox: '106.4,10.6,107.0,11.2', // ✅ Toàn TP.HCM
  });

  const url = `${NOMINATIM_API}/search?${params.toString()}`;

  try {
    const response = await fetch(url, {
      headers: {
        'User-Agent': 'SmartTrafficSystem/1.0'
      }
    });
    const data = await response.json();
    
    // ✅ Làm sạch display_name - Bỏ "Thành phố Thủ Đức"
    const cleanedData = data.map(item => ({
      ...item,
      display_name: cleanDisplayName(item.display_name)
    }));
    
    // Tính điểm ưu tiên cho mỗi kết quả
    const scoredResults = cleanedData.map(item => ({
      ...item,
      priorityScore: calculatePriorityScore(item)
    }));
    
    // Sắp xếp theo điểm ưu tiên (cao xuống thấp)
    scoredResults.sort((a, b) => b.priorityScore - a.priorityScore);
    
    // ✅ Lọc: Chỉ lấy địa chỉ trong TP.HCM
    const filteredResults = scoredResults.filter(item => {
      const lat = parseFloat(item.lat);
      const lon = parseFloat(item.lon);
      return isInHCMC(lat, lon);
    });
    
    // Log để debug
    console.log(`✅ Found ${filteredResults.length} addresses in HCMC`);
    console.log('🔍 Top results:', filteredResults.slice(0, 5).map(r => ({
      name: r.display_name.split(',').slice(0, 3).join(','),
      score: r.priorityScore,
      coords: `${parseFloat(r.lat).toFixed(4)}, ${parseFloat(r.lon).toFixed(4)}`
    })));
    
    // Trả về top 10 kết quả
    return filteredResults.slice(0, 10);
    
  } catch (error) {
    console.error("❌ Error fetching suggestions:", error);
    return [];
  }
};

/**
 * Chuyển tọa độ [lat, lng] thành một địa chỉ văn bản
 * @param {Array<number>} pos Mảng [lat, lng]
 * @returns {string} Tên địa chỉ (display_name)
 */
export const reverseGeocode = async (pos) => {
  if (!pos) return "";

  const [lat, lon] = pos;
  const url = `${NOMINATIM_API}/reverse?lat=${lat}&lon=${lon}&format=json`;

  try {
    const response = await fetch(url);
    const data = await response.json();

    // Trả về tên địa chỉ nếu có, nếu không thì trả về tọa độ
    return data.display_name || formatCoords(pos);
  } catch (error) {
    console.error("Lỗi reverseGeocode:", error);
    return formatCoords(pos); // Trả về tọa độ nếu API lỗi
  }
};
