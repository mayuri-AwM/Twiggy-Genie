import { useEffect, useState } from "react";
import { ProfileFields, fields } from "../shared";

async function exchange(profile = null) {
  const response = await fetch("/api/auth/google/session", {
    method: "POST", credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-Twiggy-Client": "web" },
    body: JSON.stringify(profile),
  });
  const body = await response.json().catch(() => ({}));
  if (response.status === 409 && body.detail?.code === "ONBOARDING_REQUIRED") return false;
  if (!response.ok) throw Error(typeof body.detail === "string" ? body.detail : "Google sign-in could not be completed.");
  sessionStorage.removeItem("conversation");
  location.assign(sessionStorage.getItem("pendingInvite") ? "/groups" : "/overview");
  return true;
}

export default function GoogleOption() {
  const status = new URLSearchParams(location.search).get("google");
  const [onboarding, setOnboarding] = useState(false);
  const [busy, setBusy] = useState(status === "complete");
  const [error, setError] = useState(status === "failed" ? "Google sign-in failed. Please try again."
    : status === "unavailable" ? "Google sign-in is not configured yet." : "");

  useEffect(() => {
    if (status !== "complete") return;
    let active = true;
    exchange().then(complete => { if (active && !complete) setOnboarding(true); })
      .catch(e => { if (active) setError(e.message); })
      .finally(() => { if (active) setBusy(false); });
    return () => { active = false; };
  }, [status]);

  return <section className="google-auth">
    {onboarding ? <form onSubmit={async e => {
      e.preventDefault();
      const form = e.currentTarget;
      setBusy(true); setError("");
      try { await exchange(fields(form)); }
      catch (err) { setError(err.message); }
      finally { setBusy(false); }
    }}>
      <h3>Complete your delivery profile</h3>
      <div className="grid"><ProfileFields /></div>
      <button className="primary" disabled={busy}>Continue to dashboard</button>
    </form> : <button type="button" disabled={busy}
      onClick={() => location.assign("/api/auth/google/start")}>
      {busy ? "Connecting…" : "Continue with Google"}
    </button>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
