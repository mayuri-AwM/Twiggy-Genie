import { useState } from "react";
export function Brand() {
  return (
    <a className="brand" href="/" aria-label="Twiggy Genie">
      <img className="brand-logo" src="/images/logo.png" alt="Twiggy Genie" />
    </a>
  );
}

export const cities = [
  "Bengaluru",
  "Pune",
  "Mumbai",
  "Delhi",
  "Hyderabad",
  "Chennai",
];
const centers = {
  Bengaluru: [12.9716,77.5946], Pune: [18.5204,73.8567], Mumbai: [19.076,72.8777],
  Delhi: [28.6139,77.209], Hyderabad: [17.385,78.4867], Chennai: [13.0827,80.2707],
};
function nearbyCity(lat, lng) {
  const rad = n => n * Math.PI / 180;
  const distance = ([a,b]) => {
    const h = Math.sin(rad(a-lat)/2)**2 + Math.cos(rad(lat))*Math.cos(rad(a))*Math.sin(rad(b-lng)/2)**2;
    return 12742 * Math.asin(Math.sqrt(Math.min(1, h)));
  };
  const [city, km] = Object.entries(centers).map(([name, point]) => [name, distance(point)])
    .sort((a,b) => a[1]-b[1])[0];
  return km <= 60 ? city : null;
}
export function ProfileFields({ profile = {} }) {
  const [city, setCity] = useState(profile.city || cities[0]);
  const [lat, setLat] = useState(profile.lat ?? "");
  const [lng, setLng] = useState(profile.lng ?? "");
  const [locationMessage, setLocationMessage] = useState("");
  function checkLocation(a, b) {
    if (a === "" || b === "") return;
    const detected = nearbyCity(Number(a), Number(b));
    if (!detected) {
      setLocationMessage("Twiggy is not available here. Available cities: " + cities.join(", ") + ".");
    } else {
      setCity(detected);
      setLocationMessage("Location matched to " + detected + ".");
    }
  }
  return (
    <>
      <label>
        City
        <select name="city" value={city} onChange={e => setCity(e.target.value)}>
          {cities.map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </label>
      <label>
        Allergens
        <input
          name="allergens"
          defaultValue={profile.allergens?.join(", ")}
          placeholder="peanut, dairy"
        />
      </label>
      <label className="wide">
        Delivery address
        <input name="address" required defaultValue={profile.address} />
      </label>
      <label>
        Latitude
        <input
          type="number"
          step="any"
          min="-90"
          max="90"
          name="lat"
          required
          value={lat} onChange={e => setLat(e.target.value)} onBlur={() => checkLocation(lat, lng)}
        />
      </label>
      <label>
        Longitude
        <input
          type="number"
          step="any"
          min="-180"
          max="180"
          name="lng"
          required
          value={lng} onChange={e => setLng(e.target.value)} onBlur={() => checkLocation(lat, lng)}
        />
      </label>
      <button
        type="button"
        className="quiet wide"
        onClick={(e) => {
          if (!navigator.geolocation) {
            setLocationMessage("Location is unavailable. Enter coordinates manually.");
            return;
          }
          navigator.geolocation.getCurrentPosition(
            (p) => {
              setLat(p.coords.latitude);
              setLng(p.coords.longitude);
              checkLocation(p.coords.latitude, p.coords.longitude);
            },
            () => setLocationMessage("Location access failed. Enter coordinates manually."),
            { timeout: 10000, maximumAge: 60000 },
          );
        }}
      >
        Use my current coordinates ↗
      </button>
      {locationMessage && <p className="wide" role="status">{locationMessage}</p>}
    </>
  );
}
export function fields(form) {
  const d = Object.fromEntries(new FormData(form));
  if ("allergens" in d) {
    d.allergens = d.allergens
      .split(",")
      .map((x) => x.trim())
      .filter(Boolean);
    for (const k of ["budget", "lat", "lng"]) if (k in d) d[k] = Number(d[k]);
  }
  return d;
}
