import React from "react";
import { MapContainer, TileLayer, LayersControl } from "react-leaflet";
import L from "leaflet";
import { useMapClickHandler } from "../hooks/useMapEvents"; // Sửa lại đường dẫn

// Import các lớp (Layer)
import MarkerLayer from "./MarkerLayer";
import RouteLayer from "./RouteLayer";
import AutoFitBounds from "./AutoFitBounds"; // Đã import
import TrafficLegend from "./TrafficLegend"; // 🆕 Traffic Legend

// Sửa lỗi icon marker mặc định của Leaflet
import icon from "leaflet/dist/images/marker-icon.png";
import iconShadow from "leaflet/dist/images/marker-shadow.png";

let DefaultIcon = L.icon({
  iconUrl: icon,
  shadowUrl: iconShadow,
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41],
});
L.Marker.prototype.options.icon = DefaultIcon;
// Kết thúc sửa lỗi icon

/**
 * Component này BẮT BUỘC phải là component con của MapContainer
 * để có thể sử dụng hook 'useMapEvents'
 */
const MapEventsHandler = () => {
  useMapClickHandler(); // Gọi hook tùy chỉnh của chúng ta
  return null;
};

export default function MapView() {
  const initialPosition = [10.7769, 106.7009]; // TP.HCM

  return (
    <div style={{ position: 'relative', height: '100%', width: '100%' }}>
      <MapContainer center={initialPosition} zoom={13} className="h-full w-full">
        {/* Đây là LayerControl bạn muốn */}
        <LayersControl position="topright">
          {/* Lớp nền (Base Layer) */}
          <LayersControl.BaseLayer checked name="OpenStreetMap">
            <TileLayer
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            />
          </LayersControl.BaseLayer>

          <LayersControl.BaseLayer name="Bản đồ Vệ tinh (ESRI)">
            <TileLayer
              url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
              attribution="Tiles &copy; Esri"
            />
          </LayersControl.BaseLayer>

          {/* Lớp phủ (Overlay) */}
          <LayersControl.Overlay checked name="Điểm đánh dấu">
            <MarkerLayer />
          </LayersControl.Overlay>

          <LayersControl.Overlay checked name="Lộ trình & Kẹt xe">
            <RouteLayer />
          </LayersControl.Overlay>
        </LayersControl>

        {/* Component xử lý sự kiện click */}
        <MapEventsHandler />

        {/* === THÊM DÒNG NÀY VÀO === */}
        {/* Component này sẽ tự động zoom khi cần */}
        <AutoFitBounds />
      </MapContainer>
      
      {/* 🆕 Traffic Legend - Outside MapContainer but inside wrapper */}
      <TrafficLegend />
    </div>
  );
}
