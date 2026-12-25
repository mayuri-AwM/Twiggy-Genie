const base = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(
  /\/$/,
  "",
);
export async function request(path, method = "GET", data, signal) {
  const token = sessionStorage.getItem("session");
  const res = await fetch(base + "/api" + path, {
    method,
    signal,
    headers: {
      ...(data && { "Content-Type": "application/json" }),
      ...(token && { Authorization: "Bearer " + token }),
    },
    body: data ? JSON.stringify(data) : undefined,
  });
  if (!res.ok) {
    const e = await res.json().catch(() => ({}));
    if (res.status === 401 && token) {
      sessionStorage.clear();
      location.assign("/login");
    }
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
