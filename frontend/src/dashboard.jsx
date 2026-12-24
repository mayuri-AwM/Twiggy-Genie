import { useEffect, useRef, useState } from "react";
import { Brand, ProfileFields, fields } from "./shared";
import { api, request, events } from "./api";

function Dishes({ rows, add, busy }) {
  return (
    <div className="dishes">
      {rows.map((d) => (
        <article key={d.id}>
          <div>
            <strong>{d.name}</strong>
            <small>
              {d.veg_type} Â· {d.eta_minutes} min Â· spice {d.spice_level}/5
            </small>
            <small>
              {d.allergens.length
                ? "Contains " + d.allergens.join(", ")
                : "No listed allergens"}
            </small>
          </div>
          <div>
            â‚¹{d.price}{" "}
            <button
              disabled={busy}
              aria-label={"Add " + d.name}
              onClick={() => add(d.id)}
            >
              +
            </button>
          </div>
        </article>
      ))}
    </div>
  );
}
export default function Dashboard() {
  const [tab, setTab] = useState(
      location.pathname === "/orders"
        ? "Orders"
        : location.pathname === "/profile"
          ? "Profile"
          : "Genie",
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
    [voice, setSpeakReplies] = useState(false),
    [listening, setListening] = useState(false);
  const cid = useRef(sessionStorage.getItem("conversation")),
    rec = useRef(null),
    last = useRef(null),
    lock = useRef(false);
  async function refresh() {
    const [c, p, o] = await Promise.all([
      api("/cart"),
      api("/profile"),
      api("/orders"),
    ]);
    setCart(c);
    setProfile(p);
    setOrders(o.orders);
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
    return () => rec.current?.abort();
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
      setError(e.message);
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  function edit(path, method, data) {
    return act(async () => {
      setCart(await api(path, method, data));
      setPreview(null);
    });
  }
  const add = (id) => edit("/cart/items", "POST", { dish_id: id });
  function listen() {
    const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Speech) return;
    if (listening) {
      rec.current.stop();
      return;
    }
    const r = new Speech();
    rec.current = r;
    r.lang = "en-IN";
    r.onresult = (e) => setMessage(e.results[0][0].transcript);
    r.onend = () => setListening(false);
    r.onerror = () => {
      setListening(false);
      setError("Microphone unavailable. Type your request below.");
    };
    try {
      r.start();
      setListening(true);
    } catch {
      setListening(false);
    }
  }
  function send(text) {
    if (!text.trim()) return;
    return act(async () => {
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
            if (e.result.order_id) setTrackedOrder(e.result.order_id);
            update();
          }
          if (e.type === "message_delta" || e.type === "error") {
            reply += e.text;
            update();
          }
        });
        if (voice && reply && window.speechSynthesis)
          window.speechSynthesis.speak(new SpeechSynthesisUtterance(reply));
      } catch (e) {
        reply = e.message;
        update();
      } finally {
        await refresh();
      }
    });
  }
  const select = (t) => {
    setTab(t);
    setError("");
  };
  return (
    <>
      <header>
        <Brand />
        <nav>
          <span>{profile?.city}</span>
          <button
            className="outline"
            onClick={() => {
              sessionStorage.clear();
              location.assign("/");
            }}
          >
            Sign out
          </button>
        </nav>
      </header>
      <main className="workspace">
        <div className="eyebrow">YOUR KITCHEN</div>
        <h2>{tab === "Genie" ? "What sounds good?" : tab}</h2>
        <div className="tabs">
          {["Genie", "Explore", "Orders", "Profile"].map((t) => (
            <button
              className={tab === t ? "selected" : ""}
              key={t}
              onClick={() => select(t)}
            >
              {t}
            </button>
          ))}
        </div>
        {error && <p role="alert">{error}</p>}
        <div className="columns">
          <section className="panel">
            {tab === "Genie" && (
              <>
                <div className="panelhead">
                  <h3>Chat with Genie</h3>
                  <button
                    disabled={busy}
                    onClick={() => {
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
                      Tell me what youâ€™d like to eat, how much youâ€™d like to
                      spend, or ask me to build a meal combo.
                    </p>
                  )}
                  {chat.map((m, i) => (
                    <div className={"bubble " + m.role} key={i}>
                      <small>{m.role === "user" ? "You" : "Genie"}</small>
                      {m.text || "Thinkingâ€¦"}
                      {m.logs?.map((l, j) => (
                        <div key={j}>
                          <small className="trace">
                            {l.tool.replaceAll("_", " ")} {l.result ? "âœ“" : "â€¦"}
                          </small>
                          {l.result?.restaurants?.map((r) => (
                            <Dishes
                              key={r.id}
                              rows={r.matching_dishes}
                              add={add}
                              busy={busy}
                            />
                          ))}
                          {l.result?.dishes && (
                            <Dishes
                              rows={l.result.dishes}
                              add={add}
                              busy={busy}
                            />
                          )}
                          {l.result?.combos?.map((combo) => (
                            <article key={combo.restaurant_id}>
                              <strong>
                                {combo.dishes.map((d) => d.name).join(" + ")}
                              </strong>
                              <p>
                                {combo.quantity_each} each Â· â‚¹{combo.total} Â·{" "}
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
                  <p role="status">Order update Â· {status || "Connectingâ€¦"}</p>
                )}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    send(msg);
                  }}
                >
                  <textarea
                    value={msg}
                    onChange={(e) => setMessage(e.target.value)}
                    maxLength={2500}
                    required
                    placeholder="Something spicy under â‚¹300â€¦"
                    aria-label="Message Genie"
                  />
                  <div className="actions">
                    <button className="primary" disabled={busy}>
                      Send â†’
                    </button>
                    {(window.SpeechRecognition ||
                      window.webkitSpeechRecognition) && (
                      <button type="button" onClick={listen}>
                        {listening ? "Stop recording" : "Dictate"}
                      </button>
                    )}
                    {window.speechSynthesis && (
                      <label className="check">
                        <input
                          type="checkbox"
                          checked={voice}
                          onChange={(e) => setSpeakReplies(e.target.checked)}
                        />
                        Speak replies
                      </label>
                    )}
                  </div>
                </form>
              </>
            )}
            {tab === "Explore" && (
              <>
                <h3>Explore restaurants</h3>
                <form
                  className="actions"
                  onSubmit={(e) => {
                    e.preventDefault();
                    act(async () => {
                      setMatches(
                        (
                          await api(
                            "/restaurants?query=" + encodeURIComponent(query),
                          )
                        ).restaurants,
                      );
                      setMenu(null);
                    });
                  }}
                >
                  <input
                    value={query}
                    aria-label="Dish or cuisine"
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Dish or cuisine"
                  />
                  <button className="primary" disabled={busy}>
                    Search
                  </button>
                </form>
                {matches?.length === 0 && <p>No compatible dishes found.</p>}
                {matches?.map((r) => (
                  <div key={r.id} className="restaurant">
                    <h3>{r.name}</h3>
                    <small>
                      {r.cuisine} Â· â˜… {r.rating}
                    </small>
                    <button
                      disabled={busy}
                      onClick={() =>
                        act(async () =>
                          setMenu(await api("/restaurants/" + r.id + "/menu")),
                        )
                      }
                    >
                      View menu
                    </button>
                    <Dishes
                      rows={
                        menu?.restaurant_id === r.id
                          ? menu.dishes
                          : r.matching_dishes
                      }
                      add={add}
                      busy={busy}
                    />
                  </div>
                ))}
              </>
            )}
            {tab === "Orders" && (
              <>
                <h3>Order history</h3>
                {!orders.length && <p>Your placed orders will appear here.</p>}
                {orders.map((o) => (
                  <article key={o.order_id}>
                    <strong>
                      â‚¹{o.total} Â· {o.status}
                    </strong>
                    <small>{o.order_id}</small>
                    <button
                      onClick={() => {
                        setOrderStatus(o.status);
                        setTrackedOrder(o.order_id);
                      }}
                    >
                      Track
                    </button>
                    {["PLACED", "ACCEPTED", "PREPARING"].includes(o.status) && (
                      <button
                        disabled={busy}
                        onClick={() =>
                          act(async () => {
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
                  </article>
                ))}
              </>
            )}
            {tab === "Profile" && profile && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const d = fields(e.currentTarget);
                  act(async () => {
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
          <aside className="panel cart">
            <div className="eyebrow">YOUR ORDER</div>
            <h3>Live cart</h3>
            {!cart ? (
              <p>Loading cartâ€¦</p>
            ) : (
              <>
                {!cart.items.length && <p>Your cart is empty.</p>}
                {cart.items.map((i) => (
                  <article key={i.id}>
                    <strong>{i.name}</strong>
                    <span>â‚¹{i.price * i.quantity}</span>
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
                        âˆ’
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
                  Total <b>â‚¹{cart.total}</b>
                </p>
                {cart.warnings.map((w) => (
                  <small key={w}>{w.replaceAll("_", " ")}</small>
                ))}
                {preview ? (
                  <>
                    <p>
                      {preview.items
                        .map((i) => i.quantity + " Ã— " + i.name)
                        .join(", ")}
                    </p>
                    <p>
                      â‚¹{preview.total} Â· {preview.eta_minutes} min
                    </p>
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
                            return;
                          }
                          setPreview(null);
                          setTrackedOrder(r.order_id);
                          await refresh();
                        })
                      }
                    >
                      {preview.status === "CONFIRM_AGAIN"
                        ? "Confirm high-value order"
                        : "Confirm order"}
                    </button>
                  </>
                ) : (
                  <button
                    className="primary"
                    disabled={busy || !cart.items.length}
                    onClick={() =>
                      act(async () => setPreview(await api("/orders/preview", "POST")))
                    }
                  >
                    Review order â†’
                  </button>
                )}
              </>
            )}
          </aside>
        </div>
      </main>
    </>
  );
}
