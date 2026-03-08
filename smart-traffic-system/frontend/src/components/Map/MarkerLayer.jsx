import React from "react";
import { Marker, Popup } from "react-leaflet";
import { useMap } from "../context/MapContext";
import L from "leaflet";

// SVG cho marker xanh lá (điểm đi)
const greenMarkerSvg = `
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 25 41" width="25" height="41">
  <path fill="#00ff00" stroke="#000" stroke-width="1" d="M12.5 0C5.6 0 0 5.6 0 12.5c0 9.4 12.5 28.5 12.5 28.5S25 21.9 25 12.5C25 5.6 19.4 0 12.5 0z"/>
  <circle cx="12.5" cy="12.5" r="6" fill="#fff"/>
</svg>`;

// SVG cho marker đỏ (điểm đến)
const redMarkerSvg = `
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 25 41" width="25" height="41">
  <path fill="#ff0000" stroke="#000" stroke-width="1" d="M12.5 0C5.6 0 0 5.6 0 12.5c0 9.4 12.5 28.5 12.5 28.5S25 21.9 25 12.5C25 5.6 19.4 0 12.5 0z"/>
  <circle cx="12.5" cy="12.5" r="6" fill="#fff"/>
</svg>`;

// Icon màu xanh cho điểm đi
const startIcon = new L.DivIcon({
  html: greenMarkerSvg,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  className: 'custom-marker'
});

// Icon màu đỏ cho điểm đến
const endIcon = new L.DivIcon({
  html: redMarkerSvg,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  className: 'custom-marker'
});

export default function MarkerLayer() {
  const { startPoint, endPoint } = useMap();

  return (
    <>
      {startPoint && (
        <Marker position={startPoint} icon={startIcon}>
          <Popup>🟢 Điểm Đi</Popup>
        </Marker>
      )}

      {endPoint && (
        <Marker position={endPoint} icon={endIcon}>
          <Popup>🔴 Điểm Đến</Popup>
        </Marker>
      )}
    </>
  );
}
