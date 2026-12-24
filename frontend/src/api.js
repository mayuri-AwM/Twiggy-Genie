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
