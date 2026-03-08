import { useMapEvents } from "react-leaflet";
import { useMap } from "../context/MapContext";
import { formatCoords } from "../utils/formatter";
import { reverseGeocode } from "../utils/geocoding"; // THÊM MỚI

/**
 * Đây là một hook tùy chỉnh.
 * Nó phải được gọi BÊN TRÔNG một component là con của <MapContainer>
 */
export const useMapClickHandler = () => {
  const {
    currentStep,
    setCurrentStep,
    setStartPoint,
    setEndPoint,
    setRoute,
    setTrafficJams,
    setRouteInfo,
    setStartAddress,
    setEndAddress,
  } = useMap();

  const map = useMapEvents({
    // CẬP NHẬT: Chuyển thành hàm async
    click: async (e) => {
      const pos = [e.latlng.lat, e.latlng.lng];

      // === DEBUG: Hiển thị tọa độ chính xác ===
      console.log("🎯 CLICKED COORDINATES:");
      console.log(`   Latitude: ${e.latlng.lat}`);
      console.log(`   Longitude: ${e.latlng.lng}`);
      console.log(`   Copy this: ${e.latlng.lat}, ${e.latlng.lng}`);
      console.log("========================================");
      // =========================================

      // === CẬP NHẬT: Lấy tên địa chỉ từ tọa độ ===
      const addressString = await reverseGeocode(pos);
      // ==========================================

      if (currentStep === "start") {
        setStartPoint(pos);
        // === CẬP NHẬT: Hiển thị tên địa chỉ ===
        setStartAddress(addressString);
        // ====================================
        setEndAddress("");
        setCurrentStep("end");

        setRoute([]);
        setTrafficJams([]);
        setRouteInfo("Thông tin lộ trình sẽ hiển thị ở đây…");
        setEndPoint(null);
      } else if (currentStep === "end") {
        setEndPoint(pos);
        // === CẬP NHẬT: Hiển thị tên địa chỉ ===
        setEndAddress(addressString);
        // ====================================
        setCurrentStep("start");
      }
    },
  });

  map.getContainer().style.cursor =
    currentStep === "start" || currentStep === "end" ? "crosshair" : "";

  return null;
};
