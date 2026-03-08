import { MapContainer, TileLayer, Marker, Popup } from "react-leaflet";
import L from "leaflet";
import { useState } from "react";

const userIcon = L.icon({
  iconUrl: "https://cdn-icons-png.flaticon.com/512/535/535239.png",
  iconSize: [40, 40],
});

export default function MapView() {
  const [position] = useState([10.762622, 106.660172]); // HCM
  const center = [10.762622, 106.660172];
  return (
    <MapContainer
      center={center}
      zoom={13}
      className="h-screen w-full"
      scrollWheelZoom={true}
    >
      <TileLayer
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution="© OpenStreetMap contributors"
      />
      {/*
      <Marker position={position} icon={userIcon}>
        <Popup>Bạn đang ở đây!</Popup>
      </Marker>
      */}
    </MapContainer>
  );
}
