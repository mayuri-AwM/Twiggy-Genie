export function Brand() {
  return (
    <a className="brand" href="/" aria-label="Twiggy Genie">
      <img className="brand-logo" src="/images/logo.png" alt="Twiggy Genie" />
    </a>
  );
}

export { cities } from "./location";
import { nearbyCity } from "./location";
import LocationFields from "./components/LocationFields";

export function ProfileFields({ profile = {} }) {
  return <>
    <LocationFields profile={profile} />
    <label className="wide">Allergens
      <input name="allergens" defaultValue={profile.allergens?.join(", ")} placeholder="peanut, dairy" />
    </label>
  </>;
}

export function deliveryFields(form) {
  const d = Object.fromEntries(new FormData(form));
  if (d.lat === "" || d.lng === "" || d.lat == null || d.lng == null)
    throw Error("Choose your current location or pin the delivery address on the map.");
  const lat = Number(d.lat), lng = Number(d.lng);
  if (nearbyCity(lat, lng) !== d.city)
    throw Error("Twiggy is unavailable at this pin or the selected city does not match.");
  return { city: d.city, address: d.address, lat, lng };
}

export function fields(form) {
  const d = Object.fromEntries(new FormData(form));
  if ("city" in d) Object.assign(d, deliveryFields(form));
  if ("allergens" in d) {
    d.allergens = d.allergens
      .split(",")
      .map((x) => x.trim())
      .filter(Boolean);
    for (const k of ["budget", "lat", "lng"]) if (k in d) d[k] = Number(d[k]);
  }
  return d;
}
