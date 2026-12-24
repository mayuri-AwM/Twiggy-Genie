export function Brand() {
  return (
    <a className="brand" href="/">
      <span className="mark">✳</span>Twiggy<span>Genie</span>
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
        Diet
        <select name="diet" defaultValue={profile.diet}>
          {["veg", "jain", "eggetarian", "nonveg"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </label>
      <label>
        Budget (₹)
        <input
          name="budget"
          min="0"
          type="number"
          step=".01"
          defaultValue={profile.budget ?? 500}
          required
        />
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
    for (const k of ["budget", "lat", "lng"]) d[k] = Number(d[k]);
  }
  return d;
}
