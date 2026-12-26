import { useEffect } from "react";
import { MapContainer, TileLayer, CircleMarker, useMap, useMapEvents } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { centers } from "../location";

function MapEvents({ city, position, onPick }) {
  const map = useMapEvents({ click: e => onPick(e.latlng.lat, e.latlng.lng) });
  useEffect(() => {
    map.setView(position || centers[city], 13);
  }, [map, city]);
  useEffect(() => {
    if (position) map.setView(position, Math.max(map.getZoom(), 14));
  }, [map, position?.[0], position?.[1]]);
  return position && <CircleMarker center={position} radius={9} pathOptions={{ color: "#405844", fillColor: "#efb833", fillOpacity: 1 }} />;
}
export default function PinMap({ city, position, onPick }) {
  return <MapContainer className="pin-map" center={position || centers[city]} zoom={13} scrollWheelZoom={false}>
    <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' />
    <MapEvents city={city} position={position} onPick={onPick} />
  </MapContainer>;
}
