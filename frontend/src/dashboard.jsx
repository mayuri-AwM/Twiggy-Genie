import { useEffect, useRef, useState } from "react";
import Sidebar, { routes } from "./components/Sidebar";
import Overview, { greeting } from "./pages/Overview";
import GroupOrders from "./pages/GroupOrders";
import { ProfileFields, fields, deliveryFields } from "./shared";
import LocationFields from "./components/LocationFields";
import { api, request, events, fetchDishImages, normalizeDishName, dishPhotoUrl } from "./api";

function ChatOrderTracker({ orderId }) {
  const [order, setOrder] = useState(null);
  const [error, setError] = useState("");
  const [active, setActive] = useState(true);
  useEffect(() => {
    if (!active || !orderId) return;
    const controller = new AbortController();
    (async () => {
      try {
        await events(await request("/orders/" + orderId + "/stream", "GET", null, controller.signal), event => {
          if (event.type === "order_status") setOrder(event.order);
        });
      } catch {
        if (!controller.signal.aborted) setError("Tracking is temporarily unavailable.");
      }
    })();
    return () => controller.abort();
  }, [orderId, active]);
  return (
    <section className="chat-tracker" aria-label="Live order tracking">
      <strong>Live order tracking</strong>
      <p role="status">{order?.status?.replaceAll("_", " ") || "Connecting to tracking…"}{error && " · " + error}</p>
      {order?.timeline?.length > 0 && <ol>
        {order.timeline.map(step => <li key={step.status}>{step.status.replaceAll("_", " ")}</li>)}
      </ol>}
      {error && <button onClick={() => { setError(""); setActive(false); setTimeout(() => setActive(true), 0); }}>Retry tracking</button>}
    </section>
  );
}

function displayName(name = "") {
  return name.replace(/(?:\s*\((?:regular|special|combo|large)\))+$/i, "").trim();
}

function DishChoice({ name, choices, add, busy }) {
  const [selected, setSelected] = useState(choices[0].id);
  const dish = choices.find((d) => d.id === selected) || choices[0];
  const [failed, setFailed] = useState(false);
  const [image, setImage] = useState(null);
  const visual = useRef(null);
  useEffect(() => {
    let active = true;
    const load = () => fetchDishImages([name], (images) => {
      if (active) setImage(images[normalizeDishName(name)] || null);
    });
    if (!("IntersectionObserver" in window)) {
      load();
      return () => { active = false; };
    }
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        observer.disconnect();
        load();
      }
    }, { rootMargin: "200px" });
    if (visual.current) observer.observe(visual.current);
    return () => { active = false; observer.disconnect(); };
  }, [name]);
  const url = dishPhotoUrl(image?.url);
  return (
    <article className="dish-choice">
      <figure className="dish-visual" ref={visual}>
        <img
          className="dish-photo"
          src={url && !failed ? url : "/images/food-illustration.svg"}
          alt={url && !failed ? name : "Food illustration"}
          onError={() => setFailed(true)}
          loading="lazy"
        />
      </figure>
      <div className="dish-details">
        <strong>{name}</strong>
        <small>{dish.allergens?.length ? "Contains " + dish.allergens.join(", ") : "No listed allergens"}</small>
        <label>
          Restaurant
          <select aria-label={"Restaurant for " + name} value={dish.id} onChange={(e) => setSelected(e.target.value)}>
            {choices.map((option) => (
              <option key={option.id} value={option.id}>
                {option.restaurantName} · ₹{option.price} · {option.eta_minutes} min
              </option>
            ))}
          </select>
        </label>
      </div>
      <button className="primary" disabled={busy} onClick={() => add(dish.id, name)}>
        Add
      </button>
    </article>
  );
}

function Dishes({ rows = [], restaurants = [], restaurantName, add, busy }) {
  const all = [
    ...rows.map((d) => ({ ...d, restaurantName: restaurantName || "Selected restaurant" })),
    ...restaurants.flatMap((r) => (r.matching_dishes || []).map((d) => ({
      ...d, restaurantName: r.name,
    }))),
  ];
  const groups = new Map();
  for (const dish of all) {
    const name = displayName(dish.name);
    const key = name.toLowerCase();
    if (!groups.has(key)) groups.set(key, { name, choices: [] });
    const choices = groups.get(key).choices;
    if (!choices.some((d) => d.restaurant_id === dish.restaurant_id)) choices.push(dish);
  }
  return (
    <div className="dish-list">
      {[...groups.entries()].map(([key, group]) => (
        <DishChoice key={key} {...group} add={add} busy={busy} />
      ))}
    </div>
  );
}

const dietLabels = {
  veg: "Vegetarian",
  nonveg: "Vegetarian and non-vegetarian",
  eggetarian: "Vegetarian and eggs",
  jain: "Jain",
};

function Microphone() {
  return (
    <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.9" strokeLinecap="round" aria-hidden="true">
      <rect x="9" y="2" width="6" height="13" rx="3" />
      <path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3M9 22h6" />
    </svg>
  );
}

function OrderPreferences({ cart, busy, save, cancel }) {
  const [diet, setDiet] = useState(cart?.order_diet || "");
  const [budget, setBudget] = useState(cart?.max_total ?? "");
  const [unlimited, setUnlimited] = useState(cart?.preferences_set && cart.max_total == null);
  return (
    <form className="order-preferences" onSubmit={(e) => {
      e.preventDefault();
      save({ diet, max_total: unlimited ? null : Number(budget) });
    }}>
      <h3>Order preferences</h3>
      <p>We’ll use this diet and budget for future orders until you change them.</p>
      <div className="preference-fields">
        <label>Diet
          <select required value={diet} onChange={(e) => setDiet(e.target.value)}>
            <option value="" disabled>Select a diet</option>
            {Object.entries(dietLabels).map(([value, text]) => (
              <option key={value} value={value}>{text}</option>
            ))}
          </select>
        </label>
        <label>Budget (₹)
          <input type="number" min="0" max="2147483647" step="1" required={!unlimited}
            disabled={unlimited} value={budget} onChange={(e) => setBudget(e.target.value)} />
        </label>
      </div>
      <label className="check"><input type="checkbox" checked={!!unlimited}
        onChange={(e) => setUnlimited(e.target.checked)} /> No budget limit</label>
      <div className="actions">
        <button className="primary" disabled={busy}>Save order preferences</button>
        {cancel && <button type="button" onClick={cancel}>Cancel</button>}
      </div>
    </form>
  );
}

const stages = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
function TrackingTimeline({ status, timeline = [] }) {
  const index = stages.indexOf(status);
  return (
    <ol className="tracking-timeline" aria-label="Order status timeline">
      {stages.map((stage, i) => (
        <li key={stage} className={i <= index ? "complete" : ""} aria-current={i === index ? "step" : undefined}>
          <span>{stage.replaceAll("_", " ").toLowerCase()}</span>
          {timeline.find((entry) => entry.status === stage)?.at && <small>
            {new Date(timeline.find((entry) => entry.status === stage).at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
          </small>}
        </li>
      ))}
      {status === "CANCELLED" && <li className="complete">Cancelled</li>}
    </ol>
  );
}

export default function Dashboard() {
  const [tab, setTab] = useState(
      Object.keys(routes).find(key => routes[key] === location.pathname) || "Genie",
    ),
    [cart, setCart] = useState(null),
    [profile, setProfile] = useState(null),
    [orders, setOrders] = useState([]),
    [preview, setPreview] = useState(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [query, setQuery] = useState(""),
    [matches, setMatches] = useState(null),
    [menu, setMenu] = useState(null),
    [msg, setMessage] = useState(""),
    [chat, setChat] = useState([]),
    [track, setTrackedOrder] = useState(null),
    [status, setOrderStatus] = useState(""),
    [speaking, setSpeaking] = useState(false),
    [listening, setListening] = useState(false),
    [liveTranscript, setLiveTranscript] = useState(""),
    [notice, setNotice] = useState(""),
    [placedOrder, setPlacedOrder] = useState(null),
    [timeline, setTimeline] = useState([]),
    [editingPreferences, setEditingPreferences] = useState(false),
    [editingDelivery, setEditingDelivery] = useState(false),
    [menuRestaurant, setMenuRestaurant] = useState(""),
    [exploreCuisine, setExploreCuisine] = useState(""),
    [exploreMeta, setExploreMeta] = useState(null),
    [toast, setToast] = useState("");
  const cid = useRef(sessionStorage.getItem("conversation")),
    rec = useRef(null),
    voiceDraft = useRef(false),
    utterance = useRef(null),
    inGenie = useRef(true),
    baseTranscript = useRef(""),
    last = useRef(null),
    toastTimer = useRef(null),
    lock = useRef(false);
  function showToast(text) {
    setToast(text);
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(""), 3000);
  }
  async function refresh() {
    // Each section renders as soon as its own request completes.
    const results = await Promise.allSettled([
      api("/cart").then(setCart),
      api("/profile").then(setProfile),
      api("/orders").then(o => setOrders(o.orders)),
    ]);
    const failed = results.find(result => result.status === "rejected");
    if (failed) throw failed.reason;
  }
  useEffect(() => {
    refresh().catch((e) => setError(e.message));
    if (cid.current)
      api("/chat/" + cid.current + "/messages")
        .then((r) =>
          setChat(
            r.messages.map((m) => ({
              role: m.role,
              text: m.content,
              logs: m.events,
            })),
          ),
        )
        .catch((e) => setError(e.message));
    return () => {
      rec.current?.abort();
      window.speechSynthesis?.cancel();
      clearTimeout(toastTimer.current);
    };
  }, []);
  useEffect(() => {
    last.current?.scrollIntoView({ block: "nearest" });
  }, [chat.length]);
  useEffect(() => {
    if (!track) return;
    const stop = new AbortController();
    (async () => {
      try {
        await events(
          await request(
            "/orders/" + track + "/stream",
            "GET",
            null,
            stop.signal,
          ),
          (e) => {
            setOrderStatus(e.order.status);
            setTimeline(e.order.timeline || []);
            setPlacedOrder((old) => old?.order_id === track ? { ...old, status: e.order.status } : old);
            setOrders((old) =>
              old.map((o) => (o.order_id === track ? { ...o, ...e.order } : o)),
            );
          },
        );
      } catch (e) {
        if (!stop.signal.aborted) setError(e.message);
      }
    })();
    return () => stop.abort();
  }, [track]);
  async function act(fn) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setNotice("");
      setError(e.message);
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  function edit(path, method, data, note = "", isToast = false) {
    return act(async () => {
      setCart(await api(path, method, data));
      setPreview(null);
      if (note) {
        setPlacedOrder(null);
        setTrackedOrder(null);
        setTimeline([]);
        if (isToast) showToast(note);
        else setNotice(note);
      }
    });
  }
  const add = (id, name) =>
    edit(
      "/cart/items",
      "POST",
      { dish_id: id },
      name ? `Added ${name} to cart` : "Added to cart",
      true,
    );
  function stopSpeaking() {
    utterance.current = null;
    window.speechSynthesis?.cancel();
    setSpeaking(false);
  }
  function speakReply(reply) {
    if (!window.speechSynthesis || !window.SpeechSynthesisUtterance || !inGenie.current) return;
    const speech = new SpeechSynthesisUtterance(reply.replace(
      /\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b/gi, ""
    ).trim());
    speech.lang = /[\u0900-\u097F]/.test(reply) ? "hi-IN" : "en-IN";
    utterance.current = speech;
    speech.onend = speech.onerror = () => {
      if (utterance.current === speech) setSpeaking(false);
    };
    setSpeaking(true);
    window.speechSynthesis.speak(speech);
  }
  function discardRecording() {
    const active = rec.current;
    rec.current = null;
    active?.abort();
    setListening(false);
    setLiveTranscript("");
  }
  useEffect(() => {
    inGenie.current = tab === "Genie" && !editingPreferences;
    if (!inGenie.current) {
      discardRecording();
      stopSpeaking();
    }
  }, [tab, editingPreferences]);

  function listen() {
    const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Speech) return;
    if (listening) {
      rec.current?.stop();
      return;
    }
    stopSpeaking();
    const existing = msg;
    baseTranscript.current =
      existing && !/\s$/.test(existing) ? existing + " " : existing;
    setLiveTranscript("");
    setError("");
    const r = new Speech();
    rec.current = r;
    r.lang = "en-IN";
    r.continuous = true;
    r.interimResults = true;
    r.onresult = (e) => {
      if (rec.current !== r) return;
      const parts = [];
      for (let i = 0; i < e.results.length; i++) {
        const transcript = e.results[i][0].transcript.trim();
        if (transcript) parts.push(transcript);
      }
      const sessionText = parts.join(" ");
      if (sessionText) voiceDraft.current = true;
      setLiveTranscript(sessionText);
      setMessage((baseTranscript.current + sessionText).slice(0, 2500));
    };
    r.onend = () => {
      if (rec.current !== r) return;
      rec.current = null;
      setListening(false);
      setLiveTranscript("");
    };
    r.onerror = (e) => {
      if (rec.current !== r) return;
      rec.current = null;
      setListening(false);
      setLiveTranscript("");
      if (e.error === "no-speech" || e.error === "aborted") return;
      setError("Microphone unavailable. Type your request below.");
    };
    try {
      r.start();
      setListening(true);
    } catch {
      rec.current = null;
      setListening(false);
      setLiveTranscript("");
      setError("Couldn’t start the microphone. Try again or type your order.");
    }
  }
  function send(text) {
    if (!text.trim() || !cart?.preferences_set) return;
    return act(async () => {
      const readAloud = voiceDraft.current;
      voiceDraft.current = false;
      discardRecording();
      stopSpeaking();
      let reply = "",
        logs = [];
      setMessage("");
      setPreview(null);
      setChat((old) => [
        ...old,
        { role: "user", text },
        { role: "assistant", text: "", logs: [] },
      ]);
      const update = () =>
        setChat((old) => [
          ...old.slice(0, -1),
          { role: "assistant", text: reply, logs: [...logs] },
        ]);
      try {
        const response = await request("/chat/stream", "POST", {
          conversation_id: cid.current,
          message: text,
        });
        await events(response, (e) => {
          if (e.type === "conversation") {
            cid.current = e.conversation_id;
            sessionStorage.setItem("conversation", cid.current);
          }
          if (e.type === "tool_start") {
            logs.push({ tool: e.name });
            update();
          }
          if (e.type === "tool_result") {
            logs[logs.length - 1] = { tool: e.name, result: e.result };
            if (e.name === "place_order" && e.result.order_id) {
              setTimeline([]);
              setTrackedOrder(null);
              setOrderStatus(e.result.status || "PLACED");
              setPlacedOrder({
                order_id: e.result.order_id,
                total: e.result.total,
                status: e.result.status || "PLACED",
              });
            }
            update();
          }
          if (e.type === "message_delta" || e.type === "error") {
            reply += e.text;
            update();
          }
        });
        if (readAloud && reply) speakReply(reply);
      } catch (e) {
        reply = e.message;
        update();
      } finally {
        await refresh();
      }
    });
  }
  function trackOrder(order) {
    setPlacedOrder(order);
    setOrderStatus(order.status || "PLACED");
    setTimeline(order.timeline || []);
    setTrackedOrder(order.order_id);
    requestAnimationFrame(() => document.getElementById("order-tracking")?.scrollIntoView({ block: "nearest" }));
  }
  function savePreferences(values) {
    act(async () => {
      setCart(await api("/cart/preferences", "PATCH", values));
      setPreview(null);
      setEditingPreferences(false);
      setMatches(null);
      setMenu(null);
      setMenuRestaurant("");
      setExploreMeta(null);
      setNotice("Order preferences saved.");
      setPlacedOrder(null);
      setTrackedOrder(null);
      setTimeline([]);
    });
  }
  async function runExploreSearch(searchText = query, cuisineFilter = exploreCuisine) {
    const trimmed = searchText.trim();
    const isSpicy = /\bspicy\b/i.test(trimmed);
    const cleanedQuery = isSpicy
      ? trimmed.replace(/\b(?:spicy|food|foods|dish|dishes|something|options)\b/gi, " ").trim().replace(/\s+/g, " ")
      : trimmed;
    const params = {
      query: cleanedQuery,
      limit: "25",
      ...(cuisineFilter ? { cuisine: cuisineFilter } : {}),
      ...(isSpicy ? { min_spice: "3" } : {}),
    };
    const found = (await api("/restaurants?" + new URLSearchParams(params).toString())).restaurants;
    let fallbackWord = "";
    let fallbackMatches = null;
    if (!found.length && cleanedQuery) {
      const words = cleanedQuery
        .split(/\s+/)
        .map((w) => w.trim())
        .filter((w) => w.length >= 3);
      if (words.length > 1 || cuisineFilter) {
        const candidates = words.length > 1 ? [...words].sort((a, b) => b.length - a.length) : [cleanedQuery];
        for (const word of candidates.slice(0, 3)) {
          const partial = (
            await api("/restaurants?" + new URLSearchParams({ query: word, limit: "25" }).toString())
          ).restaurants;
          if (partial.length) {
            fallbackWord = word;
            fallbackMatches = partial;
            break;
          }
        }
      }
    }
    setMatches(found);
    setMenu(null);
    setMenuRestaurant("");
    setExploreMeta({ query: trimmed, cuisine: cuisineFilter, fallbackWord, fallbackMatches });
  }
  useEffect(() => {
    if (tab === "Explore" && cart?.preferences_set && !editingPreferences && matches === null && !lock.current) {
      act(() => runExploreSearch(query, exploreCuisine));
    }
  }, [tab, cart?.preferences_set, editingPreferences]);
  const select = (t) => {
    history.replaceState(null, "", routes[t]);
    setTab(t);
    setEditingPreferences(false);
    setError("");
    setNotice("");
    window.scrollTo(0, 0);
  };
  const cartCount = cart?.items?.reduce((sum, item) => sum + item.quantity, 0) || 0;
  return (
    <div className="kitchen-layout">
      <Sidebar tab={tab} select={select} city={profile?.city} busy={busy} cartCount={cartCount}
        logout={() => act(async () => {
          await api("/auth/logout", "POST");
          sessionStorage.clear();
          location.replace("/");
        })} />
      <main className="workspace">
        <div className="eyebrow">YOUR KITCHEN</div>
        <h2>{tab === "Overview" ? greeting() : tab === "Genie" ? "What sounds good?" : tab}</h2>
        {error && <p role="alert">{error}</p>}
        {notice && !placedOrder && (
          <p className="notice" role="status">
            {notice}
          </p>
        )}
        {tab === "Group Orders" && cart && !cart.preferences_set && sessionStorage.getItem("pendingInvite") &&
          <p className="notice">Save your food preferences to continue to the group invitation.</p>}
        <div className={tab === "Group Orders" ? "columns group-mode" : "columns single-page"}>
          <section className="panel main-panel">
            {cart && ["Overview", "Genie", "Explore", "Group Orders", "Cart"].includes(tab) && (
              !cart.preferences_set || editingPreferences ? (
                <OrderPreferences key={String(cart.order_diet) + editingPreferences} cart={cart} busy={busy}
                  save={savePreferences} cancel={cart.preferences_set ? () => setEditingPreferences(false) : null} />
              ) : (
                <div className="order-summary">
                  <span>{dietLabels[cart.order_diet]} · {cart.max_total == null ? "No budget limit" : "Budget ₹" + cart.max_total}</span>
                  <button onClick={() => setEditingPreferences(true)}>Change preferences</button>
                </div>
              )
            )}
            {tab === "Overview" && cart?.preferences_set && !editingPreferences &&
              <Overview {...{ cart, select, add, busy }} />}
            {tab === "Group Orders" && cart?.preferences_set && !editingPreferences &&
              <GroupOrders {...{ act, busy, refresh }} />}
            {tab === "Genie" && (cart?.preferences_set || placedOrder) && !editingPreferences && (
              <div className="section-card">
                <div className="panelhead">
                  <h3>Chat with Genie</h3>
                  <button
                    disabled={busy}
                    onClick={() => {
                      discardRecording();
                      stopSpeaking();
                      voiceDraft.current = false;
                      setMessage("");
                      cid.current = null;
                      sessionStorage.removeItem("conversation");
                      setChat([]);
                    }}
                  >
                    New chat
                  </button>
                </div>
                <div className="thread">
                  {!chat.length && (
                    <p>
                      What are you craving? I’ll use your saved preferences to find a dish or build a combo.
                    </p>
                  )}
                  {chat.map((m, i) => (
                    <div className={"bubble " + m.role} key={i}>
                      <small>{m.role === "user" ? "You" : "Genie"}</small>
                      {m.text || "Thinking…"}
                      {m.logs?.map((l, j) => (
                        <div key={j}>
                          <small className="trace">
                            {l.tool.replaceAll("_", " ")} {l.result ? "✓" : "…"}
                          </small>
                          {((l.tool === "place_order" || l.tool === "track_order") && l.result?.order_id) &&
                            (l.result.order_ids || [l.result.order_id]).map(id => <ChatOrderTracker key={id} orderId={id} />)}
                          {l.result?.restaurants && (
                            <Dishes restaurants={l.result.restaurants} add={add} busy={busy} />
                          )}
                          {l.result?.dishes && (
                            <Dishes
                              rows={l.result.dishes}
                              restaurantName={l.result.restaurant_name || "Selected restaurant"}
                              add={add}
                              busy={busy}
                            />
                          )}
                          {l.result?.combos?.map((combo) => (
                            <article key={combo.restaurant_id}>
                              <strong>
                                {combo.dishes.map((d) => displayName(d.name)).join(" + ")}
                              </strong>
                              <p>
                                {combo.quantity_each} each · ₹{combo.total} ·{" "}
                                {combo.eta_minutes} min
                              </p>
                              <button
                                disabled={busy}
                                onClick={() =>
                                  act(async () => {
                                    setCart(
                                      await api("/combos", "POST", {
                                        first_dish_id: combo.dishes[0].id,
                                        second_dish_id: combo.dishes[1].id,
                                        quantity_each: combo.quantity_each,
                                        max_total: combo.max_total,
                                      }),
                                    );
                                    setPreview(null);
                                    setPlacedOrder(null);
                                    showToast("Combo added to cart");
                                  })
                                }
                              >
                                Add combo
                              </button>
                            </article>
                          ))}
                        </div>
                      ))}
                    </div>
                  ))}
                  <div ref={last} />
                </div>
                {track && (
                  <p role="status">Order update · {status || "Connecting…"}</p>
                )}
                {listening && (
                  <div className="voice-panel" role="status" aria-live="polite">
                    <div className="voice-orb-wrap">
                      <span className="voice-ring r1" />
                      <span className="voice-ring r2" />
                      <span className="voice-ring r3" />
                      <div className="voice-orb"><Microphone /></div>
                    </div>
                    <div className="voice-label">Listening…</div>
                    {liveTranscript && (
                      <div className="voice-transcript">{liveTranscript}</div>
                    )}
                    <div className="voice-bars" aria-hidden="true">
                      {Array.from({ length: 18 }).map((_, idx) => (
                        <span key={idx} />
                      ))}
                    </div>
                    <button
                      type="button"
                      className="voice-stop"
                      onClick={listen}
                    >
                      Done listening
                    </button>
                  </div>
                )}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    send(msg);
                  }}
                >
                  <textarea
                    value={msg}
                    onChange={(e) => {
                      if (!e.target.value.trim()) voiceDraft.current = false;
                      setMessage(e.target.value);
                    }}
                    maxLength={2500}
                    required
                    placeholder="Something spicy under ₹300…"
                    aria-label="Message Genie"
                  />
                  <div className="actions">
                    <button className="primary" disabled={busy || !cart?.preferences_set}>
                      Send →
                    </button>
                    {(window.SpeechRecognition ||
                      window.webkitSpeechRecognition) && (
                      <button
                        type="button"
                        className={"voice-btn" + (listening ? " active" : "")}
                        onClick={listen}
                        disabled={busy}
                        aria-pressed={listening}
                      >
                        <Microphone />
                        {listening ? "Stop recording" : "Speak to order"}
                      </button>
                    )}
                    {speaking && (
                      <button type="button" className="voice-btn" onClick={stopSpeaking}>
                        Stop speaking
                      </button>
                    )}
                  </div>
                </form>
              </div>
            )}
            {tab === "Explore" && cart?.preferences_set && !editingPreferences && (
              <div className="section-card">
                <h3>Explore restaurants</h3>
                <form
                  className="actions"
                  onSubmit={(e) => {
                    e.preventDefault();
                    act(() => runExploreSearch(query, exploreCuisine));
                  }}
                >
                  <input
                    value={query}
                    aria-label="Dish or cuisine"
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Dish or cuisine (e.g. chicken roll, dosa, paneer)"
                  />
                  <button className="primary" disabled={busy}>
                    Search
                  </button>
                  {(query || exploreCuisine || exploreMeta?.query) && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        setQuery("");
                        setExploreCuisine("");
                        act(() => runExploreSearch("", ""));
                      }}
                    >
                      Show all
                    </button>
                  )}
                </form>
                <div className="cuisine-chips" role="group" aria-label="Filter by cuisine">
                  {["", "North Indian", "South Indian", "Chinese", "Street Food", "Desserts"].map((c) => (
                    <button
                      key={c || "all"}
                      type="button"
                      disabled={busy}
                      className={exploreCuisine === c ? "selected" : ""}
                      onClick={() => {
                        setExploreCuisine(c);
                        act(() => runExploreSearch(query, c));
                      }}
                    >
                      {c || "All cuisines"}
                    </button>
                  ))}
                </div>
                {matches?.length === 0 && (
                  <div className="empty-search">
                    <p>
                      No exact matches
                      {exploreMeta?.query ? ` for "${exploreMeta.query}"` : ""}
                      {exploreMeta?.cuisine ? ` in ${exploreMeta.cuisine}` : ""}
                      {profile?.city ? ` in ${profile.city}` : ""}
                      {cart?.max_total != null ? ` within ₹${cart.max_total}` : ""}
                      {cart?.order_diet ? ` (${cart.order_diet})` : ""}.
                    </p>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        setQuery("");
                        setExploreCuisine("");
                        act(() => runExploreSearch("", ""));
                      }}
                    >
                      Browse all in {profile?.city || "your city"}
                    </button>
                    {exploreMeta?.fallbackMatches?.length > 0 && (
                      <div className="fallback-results">
                        <h4>
                          Closest matches in {profile?.city || "your city"} (matching &ldquo;{exploreMeta.fallbackWord}&rdquo;)
                        </h4>
                        <Dishes restaurants={exploreMeta.fallbackMatches} add={add} busy={busy} />
                      </div>
                    )}
                  </div>
                )}
                {matches?.length > 0 && (
                  <>
                    <Dishes restaurants={matches} add={add} busy={busy} />
                    <div className="menu-picker">
                      <label>Browse a restaurant menu
                        <select value={menuRestaurant} onChange={(e) => setMenuRestaurant(e.target.value)}>
                          <option value="">Select a restaurant</option>
                          {matches.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
                        </select>
                      </label>
                      <button disabled={!menuRestaurant || busy} onClick={() => act(async () =>
                        setMenu(await api("/restaurants/" + menuRestaurant + "/menu"))
                      )}>View menu</button>
                    </div>
                    {menu && <Dishes rows={menu.dishes}
                      restaurantName={matches.find((r) => r.id === menu.restaurant_id)?.name}
                      add={add} busy={busy} />}
                  </>
                )}
              </div>
            )}
            {tab === "Orders" && (
              <>
                {placedOrder && track === placedOrder.order_id && (
                  <section className="panel placed-order" id="order-tracking" role="status">
                    <div className="placed-header">
                      <span className="placed-badge">Order tracking</span>
                      <button
                        type="button"
                        className="dismiss-btn"
                        aria-label="Close order tracking"
                        onClick={() => {
                          setTrackedOrder(null);
                          setTimeline([]);
                        }}
                      >
                        ×
                      </button>
                    </div>
                    <h3>Live order status</h3>
                    {placedOrder.total != null && (
                      <p className="placed-meta">
                        Total ₹{placedOrder.total} ·{" "}
                        {(status || placedOrder.status || "PLACED").replaceAll("_", " ")}
                      </p>
                    )}
                    <TrackingTimeline status={status || placedOrder.status || "PLACED"} timeline={timeline} />
                  </section>
                )}
                <div className="section-card">
                  <h3>Order history</h3>
                  {!orders.length && <p>Your placed orders will appear here.</p>}
                  {orders.map((o) => (
                    <article key={o.order_id} className="order-history-row">
                      <div>
                        <strong>
                          ₹{o.total} · {o.status.replaceAll("_", " ")}
                        </strong>
                      </div>
                      <div className="order-history-actions">
                        <button onClick={() => trackOrder(o)}>Track</button>
                        {["PLACED", "ACCEPTED", "PREPARING"].includes(o.status) && (
                          <button
                            disabled={busy}
                            onClick={() =>
                              act(async () => {
                                if (!window.confirm("Cancel this order?")) return;
                                await api(
                                  "/orders/" + o.order_id + "/cancel",
                                  "POST",
                                );
                                await refresh();
                              })
                            }
                          >
                            Cancel order
                          </button>
                        )}
                      </div>
                    </article>
                  ))}
                </div>
              </>
            )}
            {tab === "Cart" && (
              <div className="cart-page-grid">
                {placedOrder && (
                  <section className="panel placed-order" id="order-tracking" role="status">
                    <div className="placed-header">
                      <span className="placed-badge">
                        {track === placedOrder.order_id ? "Order tracking" : "✓ Order placed"}
                      </span>
                      <button
                        type="button"
                        className="dismiss-btn"
                        aria-label="Dismiss order confirmation"
                        onClick={() => {
                          setPlacedOrder(null);
                          setTrackedOrder(null);
                          setTimeline([]);
                        }}
                      >
                        ×
                      </button>
                    </div>
                    <h3>
                      {track === placedOrder.order_id
                        ? "Live order status"
                        : "Order confirmed"}
                    </h3>
                    {placedOrder.total != null && (
                      <p className="placed-meta">
                        Total ₹{placedOrder.total} ·{" "}
                        {(status || placedOrder.status || "PLACED").replaceAll("_", " ")}
                      </p>
                    )}
                    {track === placedOrder.order_id ? (
                      <TrackingTimeline status={status || placedOrder.status || "PLACED"} timeline={timeline} />
                    ) : (
                      <button className="primary track-btn" onClick={() => trackOrder(placedOrder)}>
                        Track order →
                      </button>
                    )}
                  </section>
                )}
                {profile && cart && <section className="section-card delivery-card">
                  <h3>Delivery location</h3>
                  <p>{cart.delivery_location?.address || profile.address} · {cart.delivery_location?.city || profile.city}</p>
                  <p>{cart.custom_delivery ? "Using a different delivery address for this order." : "Using your saved address."}</p>
                  <button type="button" onClick={() => setEditingDelivery(!editingDelivery)}>
                    {editingDelivery ? "Close" : "Deliver to another address"}
                  </button>
                  {cart.custom_delivery && <button type="button" disabled={busy} onClick={() => act(async () => {
                    setCart(await api("/cart/delivery-location", "DELETE")); setPreview(null); setEditingDelivery(false);
                    setMatches(null);
                  })}>Use saved address</button>}
                  {editingDelivery && <form className="grid" onSubmit={e => {
                    e.preventDefault(); const form = e.currentTarget;
                    act(async () => {
                      const location = deliveryFields(form);
                      setCart(await api("/cart/delivery-location", "PATCH", location));
                      setPreview(null); setMatches(null); setEditingDelivery(false);
                    });
                  }}>
                    <LocationFields profile={cart.delivery_location || profile} />
                    <button className="primary" disabled={busy}>Save delivery location</button>
                  </form>}
                </section>}
                <div className="panel cart cart-page-card">
                  <div className="eyebrow">YOUR ORDER</div>
                  <h3>Live cart</h3>
                  {!cart ? (
                    <p>Loading cart…</p>
                  ) : (
                    <>
                      {!cart.items.length && (
                        <div className="empty-cart-state">
                          <p>
                            {placedOrder ? "Your cart is ready for a new order." : "Your cart is empty."}
                          </p>
                          <button type="button" onClick={() => select("Explore")}>
                            Browse dishes →
                          </button>
                        </div>
                      )}
                      {cart.items.map((i) => (
                        <article key={i.id}>
                          <strong>{displayName(i.name)}</strong>
                          <small>{i.restaurant_name || i.restaurant_id}</small>
                          <span>₹{i.price * i.quantity}</span>
                          <div>
                            <button
                              aria-label={"Decrease " + i.name}
                              disabled={busy}
                              onClick={() =>
                                edit(
                                  "/cart/items/" + i.id,
                                  i.quantity === 1 ? "DELETE" : "PATCH",
                                  i.quantity === 1
                                    ? undefined
                                    : { quantity: i.quantity - 1 },
                                )
                              }
                            >
                              −
                            </button>{" "}
                            {i.quantity}{" "}
                            <button
                              disabled={busy}
                              aria-label={"Increase " + i.name}
                              onClick={() =>
                                edit("/cart/items/" + i.id, "PATCH", {
                                  quantity: i.quantity + 1,
                                })
                              }
                            >
                              +
                            </button>
                          </div>
                        </article>
                      ))}
                      <p className="total">
                        Total <b>₹{cart.total}</b>
                      </p>
                      {cart.warnings
                        .filter((w) => !(!cart.items.length && w === "ORDER_PREFERENCES_REQUIRED"))
                        .map((w) => (
                          <small className="cart-warning" key={w}>
                            {w.replaceAll("_", " ").toLowerCase()}
                          </small>
                        ))}
                      {!cart.items.length && cart.warnings.includes("ORDER_PREFERENCES_REQUIRED") && (
                        <small className="cart-hint">
                          Choose your diet and budget to get started.
                        </small>
                      )}
                      {preview ? (
                        <>
                          <p>
                            {preview.items
                              .map((i) => i.quantity + " × " + displayName(i.name))
                              .join(", ")}
                          </p>
                          <p>
                            ₹{preview.total} · {preview.eta_minutes} min
                          </p>
                          {new Set(preview.items.map(i => i.restaurant_id)).size > 1 && (
                            <p className="notice">These dishes will be placed as separate orders, one per restaurant.</p>
                          )}
                          {preview.status === "CONFIRM_AGAIN" && (
                            <p className="notice">
                              High-value order (over ₹2,000). Confirm once more to
                              place it.
                            </p>
                          )}
                          <button
                            className="primary"
                            disabled={busy}
                            onClick={() =>
                              act(async () => {
                                const r = await api("/orders", "POST", {
                                  confirmation_id: preview.confirmation_id,
                                });
                                if (r.status === "CONFIRM_AGAIN") {
                                  setPreview(r);
                                  setNotice(
                                    `High-value order (₹${r.total}). Please confirm once more.`,
                                  );
                                  return;
                                }
                                setPreview(null);
                                setNotice(r.order_ids?.length > 1
                                  ? "Separate orders placed at each restaurant. View all in Orders." : "");
                                setOrderStatus(r.status || "PLACED");
                                setTrackedOrder(null);
                                setTimeline([]);
                                setPlacedOrder({
                                  order_id: r.order_id,
                                  total: r.total,
                                  status: r.status || "PLACED",
                                });
                                await refresh();
                              })
                            }
                          >
                            {preview.status === "CONFIRM_AGAIN"
                              ? "Confirm high-value order"
                              : "Confirm order"}
                          </button>
                        </>
                      ) : !cart.items.length && placedOrder ? (
                        <button className="primary order-done-btn" disabled>
                          ✓ Order placed
                        </button>
                      ) : (
                        <button
                          className="primary"
                          disabled={busy || !cart.items.length}
                          onClick={() =>
                            act(async () => setPreview(await api("/orders/preview", "POST")))
                          }
                        >
                          Review order →
                        </button>
                      )}
                    </>
                  )}
                </div>
              </div>
            )}
            {tab === "Profile" && profile && (
              <form
                className="section-card"
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = e.currentTarget;
                  act(async () => {
                    const d = fields(form);
                    setProfile(await api("/profile", "PATCH", d));
                    setPreview(null);
                    await refresh();
                  });
                }}
              >
                <h3>Delivery preferences</h3>
                <div className="grid">
                  <ProfileFields profile={profile} />
                </div>
                <button className="primary" disabled={busy}>
                  Save profile
                </button>
              </form>
            )}
          </section>
        </div>
      </main>
      {toast && (
        <div className="toast-notice" role="status" aria-live="polite">
          <span>✓ {toast}</span>
          {tab !== "Cart" && (
            <button
              type="button"
              onClick={() => {
                setToast("");
                select("Cart");
              }}
            >
              View cart →
            </button>
          )}
        </div>
      )}
    </div>
  );
}
