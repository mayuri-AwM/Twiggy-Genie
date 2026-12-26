import { useEffect, useState } from "react";
import { api, request, events } from "../api";

function GroupRoom({ initial, back, refresh, act, busy }) {
  const [group, setGroup] = useState(initial);
  const [menu, setMenu] = useState([]);
  const [invite, setInvite] = useState(null);
  const [preview, setPreview] = useState(null);
  const [notice, setNotice] = useState("");
  const [live, setLive] = useState(false);
  const path = "/groups/" + group.id;
  const open = group.status === "OPEN";
  const terminal = ["CLOSED", "DELIVERED", "CANCELLED"].includes(group.status);
  const review = open && preview?.version === group.version ? preview : null;
  const accept = next => setGroup(old => next.version >= old.version ? next : old);

  useEffect(() => {
    if (terminal) return;
    const controller = new AbortController();
    let timer;
    async function follow() {
      try {
        const res = await request(path + "/stream", "GET", null, controller.signal);
        await events(res, e => {
          if (e.type === "group" && !controller.signal.aborted) {
            accept(e.group);
            setLive(true);
          }
        });
      } catch {
        if (!controller.signal.aborted) setLive(false);
      }
      if (!controller.signal.aborted) timer = setTimeout(follow, 2500);
    }
    follow();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [path, terminal]);

  useEffect(() => {
    if (open) api(path + "/menu")
      .then(data => setMenu(data.dishes))
      .catch(() => setNotice("Couldn’t load this menu. Reopen the group to try again."));
  }, [group.restaurant_id, open]);

  const change = (line, quantity, dish) => act(async () => {
    const version = group.version;
    const next = dish
      ? await api(path + "/items", "POST", { dish_id: dish.id, quantity, version })
      : quantity
        ? await api(path + "/items/" + line.id, "PATCH", { quantity, version })
        : await api(path + "/items/" + line.id + "?version=" + version, "DELETE");
    accept(next);
    setPreview(null);
    setNotice("");
  });

  useEffect(() => {
    if (!invite) return;
    const timer = setTimeout(() => {
      setInvite(null);
      setNotice("The link expired. Get the same link again to reactivate it for two hours.");
    }, Math.max(0, Date.parse(invite.expires_at) - Date.now()));
    return () => clearTimeout(timer);
  }, [invite]);

  function getInvite() {
    act(async () => {
      const result = await api(path + "/invite", "POST");
      setInvite({ url: location.origin + "/groups#join=" + result.token, expires_at: result.expires_at });
      setNotice("");
    });
  }

  async function checkout() {
    const result = await api(path + (review ? "/checkout" : "/preview"), "POST",
      review ? { confirmation_id: review.confirmation_id } : { version: group.version });
    if (result.order_id) {
      setPreview(null);
      accept(await api(path));
      setInvite(null);
      await refresh();
    } else setPreview(result);
  }

  return <>
    <section className="section-card">
      <div className="panelhead"><button onClick={back}>← All groups</button>
        <small>{terminal ? "Finished" : live ? "● Live updates" : "Connecting…"}</small></div>
      <h3>{group.name}</h3>
      <p>{group.restaurant} · {group.members.length} {group.members.length === 1 ? "member" : "members"} · {group.host ? "Hosting" : "Joined"}</p>
      {open && group.host && <div className="actions">
        {!invite && <button className="primary" onClick={getInvite} disabled={busy}>Get invite link</button>}
        <button disabled={busy} onClick={() => {
          if (window.confirm("Close this group and invalidate the invitation?"))
            act(async () => accept(await api(path+"/close","POST")));
        }}>Close group</button>
      </div>}
      {open && invite && <div className="invite-link">
        <input aria-label="Invite link" readOnly value={invite.url} onFocus={e => e.target.select()} />
        <button onClick={async () => {
          try { await navigator.clipboard.writeText(invite.url); setNotice("Link copied."); }
          catch { setNotice("Select the link and copy it manually."); }
        }}>Copy invite</button>
      </div>}
      {open && invite && <small>Share this link with everyone. Active until {new Date(invite.expires_at).toLocaleString([], {
        day: "numeric", month: "short", hour: "numeric", minute: "2-digit",
      })}.</small>}
      {notice && open && <small role="status">{notice}</small>}
    </section>
    <div className="room-layout">
      <section className="section-card group-basket">
        <div className="panelhead"><h3>Shared cart</h3><b>₹{group.total}{group.budget != null && " / ₹" + group.budget}</b></div>
        {!open && <p className="notice" role="status">{group.status.replaceAll("_"," ")}</p>}
        {group.members.map(member => <div className="member" key={member.label}>
          <div className="panelhead"><strong>{member.label}{member.mine && " · You"}</strong>₹{member.subtotal}</div>
          {group.items.filter(line => line.member === member.label).map(line =>
            <div key={line.id} className="line-edit"><span>{line.quantity} × {line.name}</span>
              {open && line.mine && <div>
                <button disabled={busy} aria-label={"Decrease " + line.name} onClick={() => change(line,line.quantity-1)}>−</button>
                <button disabled={busy} aria-label={"Increase " + line.name} onClick={() => change(line,line.quantity+1)}>+</button>
              </div>}
            </div>)}
        </div>)}
        {open && !group.host && <small>Your host will review and confirm the order.</small>}
        {open && group.host && <>
          {review && <section className="notice" role="status">
            <b>{review.status === "CONFIRM_AGAIN" ? "Over ₹2,000 · confirm once more" : "Review group order"}</b>
            {review.items.map(item => <p key={item.id}>{item.quantity} × {item.name} · ₹{item.price * item.quantity}</p>)}
            <strong>₹{review.total} · {review.eta_minutes} min</strong>
          </section>}
          <button className="primary" disabled={busy || !group.items.length}
            onClick={() => act(async () => { try { await checkout(); } catch (e) { setPreview(null); throw e; } })}>
            {review ? review.status === "CONFIRM_AGAIN" ? "Confirm high-value order" : "Confirm group order" : "Review group order"}
          </button>
        </>}
      </section>
      {open && <section className="section-card">
        <h3>Choose your dishes</h3><small>Matches your diet and allergens and the host’s. Delivery goes to the host.</small>
        {!menu.length && <p>No available dishes yet.</p>}
        {menu.map(d => <article key={d.id} className="panelhead">
          <div><b>{d.name.replace(/\s*\((regular|special|combo|large)\)$/i,"")}</b>
            <small>₹{d.price} · {d.allergens.length ? "Contains " + d.allergens.join(", ") : "No listed allergens"}</small>
          </div><button disabled={busy} aria-label={"Add " + d.name} onClick={() => change(null,1,d)}>+ Add</button>
        </article>)}
      </section>}
    </div>
  </>;
}

function JoinGroup({ act, busy, cancel, joined }) {
  const [link, setLink] = useState(() => {
    const token = sessionStorage.getItem("pendingInvite");
    return token && token !== "invalid" ? location.origin + "/groups#join=" + token : token || "";
  });
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState("");
  const token = link.trim().split("#join=").pop().trim();
  const valid = /^[A-Za-z0-9_-]{32,128}$/.test(token);
  const invalid = "This invitation is invalid, expired or closed. Check the link with your host.";
  const ready = preview?.token === token;

  useEffect(() => {
    setError("");
    if (!valid) return;
    let current = true;
    const delay = setTimeout(async () => {
      try {
        const data = await api("/groups/invitation", "POST", { token });
        if (current) setPreview({ ...data, token });
      } catch (e) {
        if (current) setError(e.message === "invalid or expired invite" ? invalid : "Couldn’t check this invitation. Paste the link again to retry.");
      }
    }, 150);
    return () => { current = false; clearTimeout(delay); };
  }, [token, valid]);

  function submit(e) {
    e.preventDefault();
    if (!ready) return;
    act(async () => {
      try {
        const group = await api("/groups/join", "POST", { token });
        sessionStorage.removeItem("pendingInvite");
        joined(group);
      } catch (e) {
        setError(e.message === "group full" ? "This group has reached 20 members." :
          e.message === "invalid or expired invite" ? invalid : "Couldn’t join right now. Please try again.");
      }
    });
  }

  return <form className="section-card group-join" onSubmit={submit}>
    {ready ? <div>
      <small>You’re invited to</small>
      <h3>{preview.name}</h3>
      <p>{preview.restaurant} · Everyone chooses their dishes. The host places the order.</p>
    </div> : <label>Invitation link
      <input type="text" autoComplete="off" autoFocus={!link} required disabled={busy}
        placeholder="Paste your group link here" value={link === "invalid" ? "" : link}
        onChange={e => {
          sessionStorage.removeItem("pendingInvite");
          setPreview(null);
          setLink(e.target.value);
        }} />
    </label>}
    {error || (link && !valid) ? <p role="alert">{error || invalid}</p>
      : valid && !ready && <p role="status">Checking your invitation…</p>}
    <div className="actions">
      <button type="submit" className="primary" disabled={busy || !ready}>Join group</button>
      <button type="button" disabled={busy} onClick={cancel}>Cancel</button>
    </div>
  </form>;
}

export default function GroupOrders({ act, busy, refresh }) {
  const [mode, setMode] = useState(sessionStorage.getItem("pendingInvite") ? "join" : "");
  const [groups, setGroups] = useState([]);
  const [selected, setSelected] = useState(null);
  const [restaurants, setRestaurants] = useState([]);
  const [error, setError] = useState("");
  useEffect(() => {
    if (selected) return;
    api("/groups").then(setGroups).catch(e => setError(e.message));
  }, [selected]);
  useEffect(() => {
    if (mode === "create") api("/restaurants?limit=100").then(r => setRestaurants(r.restaurants)).catch(e => setError(e.message));
  }, [mode]);

  function showGroup(group) {
    setSelected(group);
    setMode("");
    setError("");
    window.scrollTo(0, 0);
  }

  function create(e) {
    e.preventDefault();
    const fields = Object.fromEntries(new FormData(e.currentTarget));
    act(async () => {
      showGroup(await api("/groups", "POST", { ...fields, budget: fields.budget === "" ? null : Number(fields.budget) }));
    });
  }

  if (selected) return <GroupRoom initial={selected} back={() => setSelected(null)} {...{refresh,act,busy}} />;
  return <>
    {mode === "join" && <JoinGroup act={act} busy={busy} joined={showGroup} cancel={() => {
      sessionStorage.removeItem("pendingInvite");
      setMode("");
    }} />}
    {!mode && <section className="group-hero">
      <div className="group-intro">
        <small>One restaurant · One delivery</small>
        <h3>Order together</h3>
        <p>Pick a restaurant and share one link. Everyone can add their own dishes to the cart.</p>
        <div className="actions">
          <button className="primary" onClick={() => setMode("create")}>Create group order</button>
          <button className="join-link" onClick={() => setMode("join")}>Join with link</button>
        </div>
      </div>
      <img src="/images/group-lunch.jpg" alt="Three friends sharing biryani, naan and curry over lunch" />
    </section>}
    {error && <p role="alert">{error}</p>}
    {mode === "create" && <form className="section-card group-form" onSubmit={create}>
        <h3>Create a group order</h3>
        <label>Group name<input name="name" placeholder="Friday lunch" required maxLength="60" /></label>
        <label>Restaurant<select name="restaurant_id" required defaultValue="">
          <option value="" disabled>Select a restaurant</option>
          {restaurants.map(r => <option key={r.id} value={r.id}>{r.name} · {r.cuisine}</option>)}
        </select></label>
        <label>Group budget (₹, optional)<input name="budget" type="number" min="0" max="2147483647" /></label>
      <div className="actions"><button className="primary" disabled={busy}>Create group</button>
        <button type="button" disabled={busy} onClick={() => setMode("")}>Cancel</button>
      </div>
    </form>}
    <section className="section-card">
      <h3>Your groups</h3>
      {!groups.length && <p>Start a group or join a friend’s invitation.</p>}
      {groups.map(g => <article className="panelhead" key={g.id}>
        <div><b>{g.name}</b><small>{g.restaurant} · {g.member_count} {g.member_count === 1 ? "member" : "members"} · ₹{g.total}{g.budget != null && " / ₹" + g.budget} · {g.status.replaceAll("_"," ")}</small></div>
        <button disabled={busy} onClick={() => act(async () => showGroup(await api("/groups/" + g.id)))}>View shared cart</button>
      </article>)}
    </section>
  </>;
}
