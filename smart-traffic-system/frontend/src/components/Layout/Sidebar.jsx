import React, { useState, useEffect, useRef } from "react"; // Thêm useState, useEffect, useRef
import {
  FaMapMarkerAlt,
  FaRoute,
  FaPlay,
  FaLocationArrow,
  FaTimes,
} from "react-icons/fa";
import { useMap } from "../context/MapContext";
import { useRoute } from "../hooks/useRoute";
import { useGeolocation } from "../hooks/useGeolocation";
// Bỏ 'formatCoords' vì geocoding.js đã import rồi
// import { formatCoords } from '../../utils/formatter';
import { fetchSuggestions } from "../utils/geocoding"; // THÊM MỚI

// Import các component UI
import Button from "../ui/Button";
import Input from "../ui/Input";
import InfoPanel from "./InfoPanel";

// Component danh sách gợi ý
const SuggestionsList = ({ suggestions, onSelect }) => {
  if (suggestions.length === 0) return null;
  return (
    <ul className="absolute z-20 mt-1 max-h-60 w-full overflow-y-auto rounded-lg border border-gray-300 bg-white shadow-lg">
      {suggestions.map((item) => (
        <li
          key={item.place_id}
          className="cursor-pointer p-3 text-sm hover:bg-gray-100"
          // Dùng onMouseDown thay vì onClick để tránh xung đột với onBlur
          onMouseDown={() => onSelect(item)}
        >
          {item.display_name}
        </li>
      ))}
    </ul>
  );
};

export default function Sidebar() {
  const {
    startPoint,
    setStartPoint,
    endPoint,
    setEndPoint,
    setCurrentStep,
    currentStep,
    clearRoute,
    isLoading,
    startAddress,
    setStartAddress,
    endAddress,
    setEndAddress,
  } = useMap();

  const { findRoute } = useRoute();
  const { getLocation, isLoading: isLoadingGeo } = useGeolocation();

  // === THÊM MỚI: State cục bộ cho gợi ý & debounce ===
  const [startSuggestions, setStartSuggestions] = useState([]);
  const [endSuggestions, setEndSuggestions] = useState([]);
  const [activeSearch, setActiveSearch] = useState(null); // 'start', 'end' hoặc null
  const debounceTimeout = useRef(null);
  // =================================================

  // === THÊM MỚI: useEffect cho Debounce tìm kiếm ĐIỂM ĐI ===
  useEffect(() => {
    // Nếu người dùng đang gõ (và địa chỉ không phải là "Vị trí của bạn")
    if (
      startAddress &&
      activeSearch === "start" &&
      startAddress !== "Vị trí của bạn"
    ) {
      // Hủy timeout cũ
      if (debounceTimeout.current) {
        clearTimeout(debounceTimeout.current);
      }
      // Tạo timeout mới
      debounceTimeout.current = setTimeout(async () => {
        const suggestions = await fetchSuggestions(startAddress);
        setStartSuggestions(suggestions);
      }, 500); // Chờ 500ms
    } else {
      setStartSuggestions([]);
    }
    // Cleanup
    return () => {
      if (debounceTimeout.current) {
        clearTimeout(debounceTimeout.current);
      }
    };
  }, [startAddress, activeSearch]); // Chạy lại khi 'startAddress' hoặc 'activeSearch' thay đổi

  // === THÊM MỚI: useEffect cho Debounce tìm kiếm ĐIỂM ĐẾN ===
  useEffect(() => {
    if (endAddress && activeSearch === "end") {
      if (debounceTimeout.current) {
        clearTimeout(debounceTimeout.current);
      }
      debounceTimeout.current = setTimeout(async () => {
        const suggestions = await fetchSuggestions(endAddress);
        setEndSuggestions(suggestions);
      }, 500);
    } else {
      setEndSuggestions([]);
    }
    // Cleanup
    return () => {
      if (debounceTimeout.current) {
        clearTimeout(debounceTimeout.current);
      }
    };
  }, [endAddress, activeSearch]);

  // === CÁC HÀM HANDLER MỚI ===

  const handleSuggestionSelect = (item, type) => {
    const pos = [parseFloat(item.lat), parseFloat(item.lon)];

    if (type === "start") {
      setStartPoint(pos);
      setStartAddress(item.display_name); // Cập nhật input
      setStartSuggestions([]); // Ẩn gợi ý
      setCurrentStep("end"); // Chuyển sang ô tiếp theo
    } else {
      setEndPoint(pos);
      setEndAddress(item.display_name);
      setEndSuggestions([]);
      setCurrentStep("start"); // Quay lại
    }
    setActiveSearch(null);
  };

  const handleAddressChange = (e, type) => {
    const value = e.target.value;
    
    // 🎯 Kiểm tra nếu input là tọa độ (format: "lat, lon" hoặc "lat,lon")
    const coordPattern = /^(-?\d+\.?\d*)\s*,\s*(-?\d+\.?\d*)$/;
    const match = value.match(coordPattern);
    
    if (match) {
      const lat = parseFloat(match[1]);
      const lon = parseFloat(match[2]);
      
      if (!isNaN(lat) && !isNaN(lon) && lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180) {
        // Valid coordinates
        if (type === "start") {
          setStartAddress(value);
          setStartPoint([lat, lon]);
          setStartSuggestions([]);
        } else {
          setEndAddress(value);
          setEndPoint([lat, lon]);
          setEndSuggestions([]);
        }
        return;
      }
    }
    
    // Normal address input
    if (type === "start") {
      setStartAddress(value);
      setStartPoint(null); // Xóa tọa độ cũ vì người dùng đang gõ
    } else {
      setEndAddress(value);
      setEndPoint(null);
    }
  };

  const handleBlur = () => {
    // Chờ 150ms mới ẩn gợi ý, để cho sự kiện onMouseDown kịp chạy
    setTimeout(() => {
      setActiveSearch(null);
    }, 150);
  };

  // === CÁC HÀM HANDLER CŨ ===
  const handleFindRouteClick = () => {
    findRoute(startPoint, endPoint);
  };

  const handleGetLocationClick = () => {
    getLocation()
      .then((pos) => {
        setStartPoint(pos);
        setStartAddress("Vị trí của bạn"); // Logic này vẫn giữ nguyên
        setCurrentStep("end");
      })
      .catch((err) => {
        alert(`Lỗi: ${err}`);
      });
  };

  return (
    <div className="flex w-1/3 flex-col gap-4">
      {/* === Ô Nhập liệu Điểm Đi (Cập nhật) === */}
      <div className="relative">
        <Input
          placeholder="Nhập địa chỉ đi..."
          value={startAddress}
          onChange={(e) => handleAddressChange(e, "start")}
          onFocus={() => {
            setCurrentStep("start");
            setActiveSearch("start");
          }}
          onBlur={handleBlur}
          isFocused={currentStep === "start"}
          icon={FaMapMarkerAlt}
          iconColor="text-blue-600"
        />
        <SuggestionsList
          suggestions={startSuggestions}
          onSelect={(item) => handleSuggestionSelect(item, "start")}
        />
      </div>

      {/* === Ô Nhập liệu Điểm Đến (Cập nhật) === */}
      <div className="relative">
        <Input
          placeholder="Nhập địa chỉ đến..."
          value={endAddress}
          onChange={(e) => handleAddressChange(e, "end")}
          onFocus={() => {
            setCurrentStep("end");
            setActiveSearch("end");
          }}
          onBlur={handleBlur}
          isFocused={currentStep === "end"}
          icon={FaMapMarkerAlt}
          iconColor="text-red-500"
        />
        <SuggestionsList
          suggestions={endSuggestions}
          onSelect={(item) => handleSuggestionSelect(item, "end")}
        />
      </div>

      {/* Cụm Nút Bấm (Không đổi) */}
      <div className="mt-4 flex flex-col gap-3">
        <Button
          variant="primary"
          onClick={handleFindRouteClick}
          disabled={isLoading || !startPoint || !endPoint}
        >
          <FaRoute /> {isLoading ? "Đang tìm..." : "Tìm đường"}
        </Button>
        <Button 
          variant="success" 
          disabled={!startPoint || !endPoint || isLoading}
          onClick={() => alert('Tính năng Navigation đang phát triển!\n\nTrong tương lai sẽ:\n- Theo dõi vị trí thời gian thực\n- Hướng dẫn rẽ bằng giọng nói\n- Cập nhật route khi lệch đường')}
        >
          <FaPlay /> Bắt đầu
        </Button>
        <div className="flex items-center justify-center gap-4">
          <Button
            variant="location"
            className="flex-1"
            onClick={handleGetLocationClick}
            disabled={isLoadingGeo}
          >
            <FaLocationArrow /> {isLoadingGeo ? "..." : "Vị trí"}
          </Button>
          <Button variant="secondary" className="flex-1" onClick={clearRoute}>
            <FaTimes /> Xoá
          </Button>
        </div>
      </div>

      {/* Bảng thông tin lộ trình (Không đổi) */}
      <InfoPanel />
    </div>
  );
}
