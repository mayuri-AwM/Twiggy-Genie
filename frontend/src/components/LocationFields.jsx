import { lazy, Suspense, useState } from "react";

import { cities, nearbyCity } from "../location";



const PinMap = lazy(() => import("./PinMap"));

export default function LocationFields({ profile = {} }) {

  const [city, setCity] = useState(profile.city || "Bengaluru");

  const [address, setAddress] = useState(profile.address || "");

  const [position, setPosition] = useState(

    profile.lat != null && profile.lng != null ? [Number(profile.lat), Number(profile.lng)] : null);

  const [mapOpen, setMapOpen] = useState(false);

  const [message, setMessage] = useState("");

  function pick(lat, lng) {

    const detected = nearbyCity(lat, lng);

    if (!detected) {

      setPosition(null);

      setMessage("Twiggy is unavailable here. Supported cities: " + cities.join(", ") + ".");

      return;

    }

    setCity(detected);

    setPosition([lat, lng]);

    setMessage("Delivery pin set in " + detected + ".");

  }

  function current() {

    if (!navigator.geolocation) return setMessage("Location is unavailable. Choose a city and pin the map.");

    setMessage("Finding your location…");

    navigator.geolocation.getCurrentPosition(p => pick(p.coords.latitude, p.coords.longitude),

      () => setMessage("Location access failed. Choose a city and pin the map."),

      { timeout: 10000, maximumAge: 0 });

  }

  return <div className="location-fields wide">

    <label>Delivery address

      <input name="address" required maxLength={500} value={address} onChange={e => setAddress(e.target.value)}

        placeholder="Flat, building, street and area" autoComplete="street-address" />

    </label>

    <label>Delivery city

      <select name="city" value={city} onChange={e => {

        setCity(e.target.value); setPosition(null); setMessage("Pin the delivery location in this city.");

      }}>

        {cities.map(c => <option key={c}>{c}</option>)}

      </select>

    </label>

    <input type="hidden" name="lat" value={position?.[0] ?? ""} />

    <input type="hidden" name="lng" value={position?.[1] ?? ""} />

    <div className="location-actions">

      <button type="button" onClick={current}>Use my current location</button>

      <button type="button" aria-expanded={mapOpen} onClick={() => setMapOpen(!mapOpen)}>

        {mapOpen ? "Close map" : "Pin on map"}

      </button>

    </div>

    {mapOpen && <>

      <p>Choose the city, then click the map at the delivery address. Enter the full address above.</p>

      <Suspense fallback={<p>Loading map…</p>}>

        <PinMap city={city} position={position} onPick={pick} />

      </Suspense>

    </>}

    <p role="status">{message || (position ? "Delivery pin saved." : "Choose your current location or pin the address on the map.")}</p>

  </div>;

}

