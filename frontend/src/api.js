// Clear credentials left behind by the previous browser client.
sessionStorage.removeItem("session");

// Timings are available in DevTools Performance and the console. Do not log payloads.
function recordTiming(label, start) {
  const duration = performance.now() - start;
  performance.measure(label, { start, duration });
  console.debug(`[Twiggy timing] ${label}: ${Math.round(duration)} ms`);
}

export async function request(path, method = "GET", data, signal) {
  const start = performance.now();
  const route = path.split("?")[0].replace(/[0-9a-f]{8}-[0-9a-f-]{27,}/gi, ":id");
  const res = await fetch("/api" + path, {
    credentials: "same-origin",
    method,
    signal,
    headers: {
      ...(data && { "Content-Type": "application/json" }),
      "X-Twiggy-Client": "web",
    },
    body: data ? JSON.stringify(data) : undefined,
  });
  recordTiming(`API ${method} ${route}`, start);
  if (!res.ok) {
    const e = await res.json().catch(() => ({}));
    if (res.status === 401 && path !== "/auth/login") {
      sessionStorage.removeItem("conversation");
      location.assign("/login");
    }
    if (e.detail?.code === "LOCATION_NOT_SERVED")
      throw Error("Twiggy is not available here. Available cities: " + e.detail.cities.join(", ") + ".");
    if (e.detail?.code === "CITY_COORDINATES_MISMATCH")
      throw Error("Coordinates match " + e.detail.detected_city + ". Select that city or update the coordinates.");
    throw Error(
      typeof e.detail === "string"
        ? e.detail
        : (e.detail?.code || "Request failed")
            .replaceAll("_", " ")
            .toLowerCase(),
    );
  }
  return res;
}
export async function api(...args) {
  return (await request(...args)).json();
}
export async function events(res, onEvent) {
  const reader = res.body.getReader(),
    decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let split;
      while ((split = buffer.indexOf("\n\n")) >= 0) {
        const frame = buffer.slice(0, split);
        buffer = buffer.slice(split + 2);
        if (frame.startsWith("data: ")) onEvent(JSON.parse(frame.slice(6)));
      }
    }
  } finally {
    reader.releaseLock();
  }
}

const dishImageCache = new Map();
const pendingImagePromises = new Map();

export function normalizeDishName(name = "") {
  return name
    .replace(/\s*\([^)]*\)\s*/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();
}

export function dishPhotoUrl(value) {
  if (!value) return "";
  try {
    const url = new URL(value);
    if (url.hostname === "images.unsplash.com") {
      url.searchParams.set("w", "800");
      url.searchParams.set("q", "80");
    }
    return url.toString();
  } catch {
    return "";
  }
}

export async function fetchDishImages(names, onUpdate) {
  const keys = [...new Set(names.map(normalizeDishName).filter(Boolean))];
  const waiting = new Set();
  const missing = [];
  for (const key of keys) {
    if (dishImageCache.has(key)) continue;
    if (pendingImagePromises.has(key)) waiting.add(pendingImagePromises.get(key));
    else missing.push(key);
  }
  const snapshot = () => Object.fromEntries(
    keys.filter((key) => dishImageCache.has(key)).map((key) => [key, dishImageCache.get(key)])
  );
  const publish = () => onUpdate?.(snapshot());
  publish();
  for (let i = 0; i < missing.length; i += 6) {
    const batch = missing.slice(i, i + 6);
    const req = api("/images/dishes", "POST", { names: batch })
      .then((res) => {
        for (const key of batch) {
          if (res.images?.[key]?.url) dishImageCache.set(key, res.images[key]);
        }
      })
      .catch(() => {})
      .finally(() => batch.forEach((key) => pendingImagePromises.delete(key)));
    batch.forEach((key) => pendingImagePromises.set(key, req));
    waiting.add(req);
  }
  await Promise.all([...waiting].map((request) => request.then(publish)));
  return snapshot();
}
