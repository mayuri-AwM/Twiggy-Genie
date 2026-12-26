export const centers = {
  Bengaluru: [12.9716, 77.5946], Pune: [18.5204, 73.8567], Mumbai: [19.076, 72.8777],
  Delhi: [28.6139, 77.209], Hyderabad: [17.385, 78.4867], Chennai: [13.0827, 80.2707],
};
export const cities = Object.keys(centers);
export function nearbyCity(lat, lng) {
  if (!Number.isFinite(lat) || !Number.isFinite(lng) || Math.abs(lat) > 90 || Math.abs(lng) > 180) return null;
  const rad = n => n * Math.PI / 180;
  const distance = ([a,b]) => {
    const h = Math.sin(rad(a-lat)/2)**2 + Math.cos(rad(lat))*Math.cos(rad(a))*Math.sin(rad(b-lng)/2)**2;
    return 12742 * Math.asin(Math.sqrt(Math.min(1, h)));
  };
  const [city, km] = Object.entries(centers).map(([name, point]) => [name, distance(point)])
    .sort((a,b) => a[1]-b[1])[0];
  return km <= 60 ? city : null;
}
