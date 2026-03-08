import { useEffect } from "react";
// Đổi tên 'useMap' của leaflet thành 'useLeafletMap'
import { useMap as useLeafletMap } from "react-leaflet";
// Đổi tên 'useMap' của context thành 'useAppMap'
import { useMap as useAppMap } from "../context/MapContext";
import L from "leaflet";

export default function AutoFitBounds() {
  // Lấy đối tượng map của Leaflet
  const map = useLeafletMap();
  // Lấy 2 điểm từ context của chúng ta
  const { startPoint, endPoint } = useAppMap();

  useEffect(() => {
    // Chỉ hoạt động khi có CẢ HAI điểm
    if (startPoint && endPoint) {
      // Tạo một đối tượng 'bounds' (khung)
      const bounds = L.latLngBounds([startPoint, endPoint]);

      // Ra lệnh cho bản đồ "bay" (animate) đến khung đó
      map.flyToBounds(bounds, {
        padding: [50, 50], // Thêm 50px đệm
      });
    }
  }, [startPoint, endPoint, map]); // Chạy lại mỗi khi 2 điểm này thay đổi

  return null; // Component này không render gì cả
}
