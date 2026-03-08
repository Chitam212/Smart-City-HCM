import React, { createContext, useState, useContext } from "react";

// 1. Tạo Context
const MapContext = createContext();

// 2. Tạo Provider (Component "bọc" toàn bộ ứng dụng)
export function MapProvider({ children }) {
  // Trạng thái (state) toàn cục
  const [startPoint, setStartPoint] = useState(null); // [lat, lng]
  const [endPoint, setEndPoint] = useState(null); // [lat, lng]

  // === THÊM MỚI: State cho văn bản hiển thị trên Input ===
  const [startAddress, setStartAddress] = useState("");
  const [endAddress, setEndAddress] = useState("");
  // ===================================================

  const [route, setRoute] = useState([]); // mảng [lat, lng] cho Polyline
  const [trafficJams, setTrafficJams] = useState([]); // mảng { id, location, desc }
  const [routeInfo, setRouteInfo] = useState(
    "Thông tin lộ trình sẽ hiển thị ở đây…",
  );
  const [directions, setDirections] = useState([]); // ⭐ THÊM: Hướng dẫn chi tiết từng bước
  const [routeSegments, setRouteSegments] = useState([]); // 🎨 THÊM: Segments với traffic levels
  const [alternativeRoute, setAlternativeRoute] = useState(null); // 🚦 THÊM: Route thay thế (không chọn)

  const [isLoading, setIsLoading] = useState(false);
  const [currentStep, setCurrentStep] = useState("start"); // 'start' hoặc 'end'

  // Hàm tiện ích để reset
  const clearRoute = () => {
    setStartPoint(null);
    setEndPoint(null);
    // === CẬP NHẬT: Reset cả state văn bản ===
    setStartAddress("");
    setEndAddress("");
    // ======================================
    setRoute([]);
    setTrafficJams([]);
    setDirections([]); // ⭐ THÊM
    setRouteSegments([]); // 🎨 THÊM
    setAlternativeRoute(null); // 🚦 THÊM
    setRouteInfo("Thông tin lộ trình sẽ hiển thị ở đây…");
    setCurrentStep("start");
  };

  // Giá trị được cung cấp cho tất cả component con
  const value = {
    startPoint,
    setStartPoint,
    endPoint,
    setEndPoint,
    // === THÊM MỚI: Cung cấp state văn bản ===
    startAddress,
    setStartAddress,
    endAddress,
    setEndAddress,
    // ========================================
    route,
    setRoute,
    trafficJams,
    setTrafficJams,
    directions, // ⭐ THÊM
    setDirections, // ⭐ THÊM
    routeSegments, // 🎨 THÊM
    setRouteSegments, // 🎨 THÊM
    alternativeRoute, // 🚦 THÊM
    setAlternativeRoute, // 🚦 THÊM
    routeInfo,
    setRouteInfo,
    isLoading,
    setIsLoading,
    currentStep,
    setCurrentStep,
    clearRoute,
  };

  return <MapContext.Provider value={value}>{children}</MapContext.Provider>;
}

// 3. Tạo Hook tùy chỉnh (để dễ dàng truy cập Context)
export const useMap = () => {
  const context = useContext(MapContext);
  if (context === undefined) {
    throw new Error("useMap must be used within a MapProvider");
  }
  return context;
};
