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
export function ProfileFields({ profile = {} }) {
  return (
    <>
      <label>
        City
        <select name="city" defaultValue={profile.city}>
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
          defaultValue={profile.lat}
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
          defaultValue={profile.lng}
        />
      </label>
      <button
        type="button"
        className="quiet wide"
        onClick={(e) => {
          const form = e.currentTarget.form;
          if (!navigator.geolocation) {
            form.elements.lat.focus();
            return;
          }
          navigator.geolocation.getCurrentPosition(
            (p) => {
              form.elements.lat.value = p.coords.latitude;
              form.elements.lng.value = p.coords.longitude;
            },
            () => form.elements.lat.focus(),
          );
        }}
      >
        Use my current coordinates ↗
      </button>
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
