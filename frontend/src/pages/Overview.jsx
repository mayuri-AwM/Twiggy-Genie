import { useEffect, useState } from "react";
import { api, dishPhotoUrl, fetchDishImages, normalizeDishName } from "../api";

export function greeting() {
  const hour = (new Date().getUTCHours() + new Date().getUTCMinutes() / 60 + 5.5) % 24;
  return hour < 5 || hour >= 16 ? "Good evening" : hour < 12 ? "Good morning" : "Good afternoon";
}

function localPeriod() {
  const hour = (new Date().getUTCHours() + new Date().getUTCMinutes() / 60 + 5.5) % 24;
  return hour >= 5 && hour < 12 ? "Morning" : hour >= 12 && hour < 16 ? "Afternoon" : hour >= 16 && hour < 20 ? "Evening" : "Night";
}

export default function Overview({ cart, select, add, busy }) {
  const [data, setData] = useState(null);
  const [photos, setPhotos] = useState({});
  const [moodImages, setMoodImages] = useState([]);
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    setError("");
    setData(null);
    api("/suggestions").then(result => {
      if (!live) return;
      setData(result);
      fetchDishImages(result.suggestions.map(d => d.name), images => { if (live) setPhotos(images); });
      const params = new URLSearchParams({
        period: result.time_period || localPeriod(),
        condition: result.weather?.condition || "",
      });
      api("/images/mood?" + params.toString())
        .then(res => { if (live && res?.images?.length) setMoodImages(res.images); })
        .catch(() => {});
    }).catch(() => {
      if (!live) return;
      setError("Suggestions are unavailable. You can still browse Explore.");
      api("/images/mood?" + new URLSearchParams({ period: localPeriod() }).toString())
        .then(res => { if (live && res?.images?.length) setMoodImages(res.images); })
        .catch(() => {});
    });
    return () => { live = false; };
  }, [cart.version]);
  const weather = data?.weather;
  const periodLabel = data?.time_period || localPeriod();
  const hasCollage = moodImages.length > 0;
  return <>
    <section className={"meal-banner" + (hasCollage ? " has-collage" : "")}>
      {hasCollage && (
        <div className="banner-collage" aria-hidden="true">
          {Array.from({ length: 8 }).map((_, idx) => (
            <img
              key={idx}
              src={moodImages[idx % moodImages.length]}
              alt=""
              loading="lazy"
            />
          ))}
        </div>
      )}
      <div className="banner-overlay">
        <div className="banner-pill">
          <small>
            {periodLabel} in {data?.city || "your city"}
            {weather ? ` · ${Math.round(weather.temperature)}°C ${weather.condition}` : ""}
          </small>
          <h3>What’s on the menu?</h3>
          <button onClick={() => select("Genie")} className="primary">Ask Genie ↗</button>
        </div>
      </div>
    </section>
    {error && <p role="status">{error}</p>}
    <section>
      <div className="panelhead"><h3>For you</h3><button className="quiet" onClick={() => select("Explore")}>Explore all →</button></div>
      {!data && !error && <p role="status">Finding dishes for you…</p>}
      {data?.suggestions.length === 0 && <p>No dishes fit the remaining budget and preferences.</p>}
      <div className="meal-picks">
        {data?.suggestions.map(d => <div className="meal-pick" key={d.id}>
          <img alt="" loading="lazy" decoding="async" src={dishPhotoUrl(photos[normalizeDishName(d.name)]?.url) || "/images/food-illustration.svg"}
            onError={e => { e.currentTarget.hidden = true; }} />
          <small>{d.reason}</small><strong>{d.name}</strong><small>{d.restaurant} · {d.eta_minutes} min</small>
          <small>{d.allergens.length ? "Contains " + d.allergens.join(", ") : "No listed allergens"}</small>
          <div className="panelhead"><b>₹{d.price}</b>
            <button disabled={busy} aria-label={"Add " + d.name} onClick={() => add(d.id, d.name)}>+ Add</button>
          </div>
        </div>)}
      </div>
    </section>
  </>;
}
