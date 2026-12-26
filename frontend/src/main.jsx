import { useState } from "react";
import { createRoot } from "react-dom/client";
import { api } from "./api";
import { Brand, ProfileFields, fields } from "./shared";
import Dashboard from "./dashboard";
import GoogleOption from "./components/GoogleOption";
import "./styles.css";
import "./styles/dashboard.css";

// Rotate a small set of Unsplash photos without exposing a key or calling search.
const foodPhotos = [
  "1565299624946-b28f40a0ae38",
  "1546069901-ba9599a7e63c",
  "1565557623262-b51c2513a641",
  "1473093295043-cdd812d0e601",
  "1547592180-85f173990554",
  "1603894584373-5ac82b2ae398",
];

function nextFoodPhoto() {
  let recent = [];
  try {
    const stored = JSON.parse(localStorage.getItem("twiggy.foodPhotos"));
    if (Array.isArray(stored)) recent = stored.slice(-4);
  } catch { /* Storage can be disabled in private browsing. */ }
  const choices = foodPhotos.filter((id) => !recent.includes(id));
  const id = choices[Math.floor(Math.random() * choices.length)];
  try {
    localStorage.setItem("twiggy.foodPhotos", JSON.stringify([...recent, id]));
  } catch { /* The photo still works without storage. */ }
  return id;
}

function FoodPhoto() {
  const [id, setId] = useState(nextFoodPhoto);
  return (
    <img
      src={id ? "https://images.unsplash.com/photo-" + id + "?auto=format&fit=crop&w=1200&q=82" : "/images/harvest-bowl.jpg"}
      alt=""
      referrerPolicy="no-referrer"
      onError={id ? () => setId(null) : undefined}
    />
  );
}

function Header() {
  return (
    <header>
      <Brand />
      <nav>
        <a href="/#how">How it works</a>
        <a className="outline" href="/login">
          Sign in ↗
        </a>
      </nav>
    </header>
  );
}
function Landing() {
  return (
    <>
      <Header />
      <main className="landing">
        <section className="hero">
          <div className="copy">
            <div className="eyebrow">
              <i /> YOUR PERSONAL FOOD ASSISTANT
            </div>
            <h1>
              Good food.
              <br />
              <em>Your way.</em>
            </h1>
            <p>
              Tell Genie what you’re craving. Find a meal that fits your taste,
              your diet and your budget.
            </p>
            <div className="actions">
              <a className="primary" href="/register">
                Find my meal <b>→</b>
              </a>
              <a className="quiet" href="/login">
                Sign in ↗
              </a>
            </div>
          </div>
          <figure>
            <FoodPhoto />
            <figcaption>
              <span className="dot" /> The Genie kitchen
            </figcaption>
          </figure>
        </section>
        <section className="how" id="how">
          <div className="eyebrow">HOW IT WORKS</div>
          <h2>From craving to cart.</h2>
          <div className="steps">
            {[
              [
                "01",
                "Tell Genie",
                "Start with a craving, a budget or a dietary preference.",
              ],
              [
                "02",
                "Make it yours",
                "Explore matching dishes and adjust your cart.",
              ],
              [
                "03",
                "Review & confirm",
                "Check the total and ETA before placing your order.",
              ],
            ].map(([n, t, d]) => (
              <article key={n}>
                <small>{n}</small>
                <h3>{t}</h3>
                <p>{d}</p>
              </article>
            ))}
          </div>
        </section>
      </main>
      <div className="marquee-band" aria-label="Twiggy Genie highlights">
        <div className="marquee-track">
          {[0, 1].map((dup) => (
            <div className="marquee-group" key={dup} aria-hidden={dup === 1}>
              {[
                "Crave It, Ask Genie",
                "Bold Flavours",
                "Diet-Safe Picks",
                "Fresh Combos Daily",
                "Zero Guesswork",
                "Live Order Tracking",
                "Allergen Checked",
              ].map((quote) => (
                <span className="marquee-item" key={quote}>
                  <span>{quote}</span>
                  <span className="marquee-star" aria-hidden="true">✦</span>
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>
      <footer className="site-footer">
        <div className="footer-inner">
          <div className="footer-top">
            <div className="footer-logo-wrap">
              <Brand />
            </div>
            <div className="footer-social">
              <span className="footer-social-label">Find us on</span>
              <div className="social-icons" aria-label="Social media">
                <a href="https://youtube.com/@twiggygenie.example" target="_blank" rel="noreferrer" aria-label="YouTube">
                  <svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true">
                    <path d="M21.6 7.2a2.7 2.7 0 0 0-1.9-1.9C18 4.8 12 4.8 12 4.8s-6 0-7.7.5a2.7 2.7 0 0 0-1.9 1.9C2 8.9 2 12 2 12s0 3.1.4 4.8a2.7 2.7 0 0 0 1.9 1.9c1.7.5 7.7.5 7.7.5s6 0 7.7-.5a2.7 2.7 0 0 0 1.9-1.9c.4-1.7.4-4.8.4-4.8s0-3.1-.4-4.8ZM10 15.2V8.8L15.6 12 10 15.2Z" />
                  </svg>
                </a>
                <a href="https://facebook.com/twiggygenie.example" target="_blank" rel="noreferrer" aria-label="Facebook">
                  <svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true">
                    <path d="M13.5 21v-7.5H16l.4-3h-2.9V8.6c0-.9.3-1.5 1.5-1.5h1.5V4.4c-.3 0-1.2-.1-2.2-.1-2.2 0-3.7 1.3-3.7 3.8v2.4H8v3h2.6V21h2.9Z" />
                  </svg>
                </a>
                <a href="https://instagram.com/twiggygenie.example" target="_blank" rel="noreferrer" aria-label="Instagram">
                  <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <rect x="3" y="3" width="18" height="18" rx="5" />
                    <circle cx="12" cy="12" r="4" />
                    <circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none" />
                  </svg>
                </a>
                <a href="https://x.com/twiggygenie.example" target="_blank" rel="noreferrer" aria-label="X">
                  <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true">
                    <path d="M18.2 3h2.9l-6.3 7.2L22 21h-5.8l-4.5-6-5.2 6H3.6l6.7-7.7L2.5 3h5.9l4.1 5.5L18.2 3Zm-1 16.3h1.6L7.4 4.6H5.7l11.5 14.7Z" />
                  </svg>
                </a>
              </div>
            </div>
          </div>
          <div className="footer-grid">
            <div className="footer-col">
              <h4>Cities we serve</h4>
              <ul className="footer-list">
                <li>Bengaluru</li>
                <li>Pune</li>
                <li>Mumbai</li>
                <li>Delhi</li>
                <li>Hyderabad</li>
                <li>Chennai</li>
              </ul>
            </div>
            <div className="footer-col">
              <h4>Our promise</h4>
              <ul className="footer-list">
                <li>Diet &amp; allergen checked</li>
                <li>Single-restaurant ETA</li>
                <li>Explicit order preview</li>
                <li>Live status tracking</li>
              </ul>
            </div>
            <div className="footer-col">
              <h4>Quick links</h4>
              <nav className="footer-links" aria-label="Footer navigation">
                <a href="/#how">How it works</a>
                <a href="/register">Create account</a>
                <a href="/login">Sign in</a>
              </nav>
            </div>
            <div className="footer-col">
              <h4>Contact us</h4>
              <p>Twiggy Genie Technologies Pvt. Ltd.</p>
              <p>42 Indiranagar 100 Feet Road, Bengaluru, Karnataka 560038</p>
              <p>
                <a href="tel:+918041230000">+91 80 4123 0000</a>
              </p>
              <p>
                <a href="mailto:support@twiggygenie.example">
                  support@twiggygenie.example
                </a>
              </p>
              <small>Daily, 9:00 AM – 11:00 PM IST</small>
            </div>
          </div>
          <div className="footer-help">
            We are here to help you. Call us at{" "}
            <a href="tel:+918041230000">+91 80 4123 0000</a>
          </div>
          <div className="footer-bottom">
            <span>© 2026 Twiggy Genie · Bengaluru, India</span>
            <small>Sample contact &amp; social details for demo use</small>
          </div>
        </div>
      </footer>
    </>
  );
}
function Auth({ signup }) {
  const [error, E] = useState(""),
    [busy, B] = useState(false),
    [slow, setSlow] = useState(false);
  return (
    <>
      <Header />
      <main className="auth">
        <div className="auth-card">
          <aside className="auth-media">
            <FoodPhoto />
          </aside>
          <div className="auth-form">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const form = e.currentTarget;
              B(true);
              E("");
              const timer = setTimeout(() => setSlow(true), 5000);
              try {
                const data = fields(form);
                const result = await api(
                  signup ? "/auth/signup" : "/auth/login",
                  "POST",
                  data,
                );
                // An older API may return a bearer token without a browser cookie.
                // Never save that credential or navigate to a protected page with it.
                if (!signup && result?.signed_in !== true) {
                  E("The sign-in service needs an update. Please try again after the server is updated.");
                  return;
                }
                sessionStorage.removeItem("conversation");
                location.assign(signup ? "/login?registered=1" : sessionStorage.getItem("pendingInvite") ? "/groups" : "/overview");
              } catch (err) {
                E(err.message);
              } finally {
                clearTimeout(timer);
                setSlow(false);
                B(false);
              }
            }}
          >
            <div className="eyebrow">
              <i /> TWIGGY GENIE
            </div>
            <h2>{signup ? "Set your table." : "Welcome back."}</h2>
            <p>
              {signup
                ? "Create your account and delivery profile."
                : new URLSearchParams(location.search).has("registered")
                  ? "If the address was available, your account is ready. Please sign in."
                  : "Sign in to your kitchen."}
            </p>
            {sessionStorage.getItem("pendingInvite") &&
              <p className="notice">Your group invitation will be ready after you sign in.</p>}
            <div className="grid">
              <label className="wide">
                Email
                <input name="email" type="email" autoComplete="email" required />
              </label>
              <label className="wide">
                Password
                <input
                  name="password"
                  type="password"
                  minLength={signup ? 12 : 1}
                  maxLength={128}
                  autoComplete={signup ? "new-password" : "current-password"}
                  placeholder={signup ? "At least 12 characters" : ""}
                  required
                />
              </label>
              {signup && <ProfileFields />}
            </div>
            {error && <p role="alert">{error}</p>}
            {slow && <p role="status">The server is taking longer than usual. It may take a minute to wake up.</p>}
            <div className="auth-actions">
              <button className="primary" disabled={busy}>
                {busy
                  ? "Please wait…"
                  : signup
                    ? "Create account →"
                    : "Sign in →"}
              </button>
              <a className="quiet" href={signup ? "/login" : "/register"}>
                {signup ? "Already registered? Sign in" : "New here? Register"}
              </a>
            </div>
          </form>
          <GoogleOption />
          </div>
        </div>
      </main>
    </>
  );
}
const path = location.pathname;
function captureInvitation() {
  if (location.pathname !== "/groups" || !location.hash.startsWith("#join=")) return false;
  const token = location.hash.slice(6).trim();
  sessionStorage.setItem("pendingInvite", /^[A-Za-z0-9_-]{32,128}$/.test(token) ? token : "invalid");
  history.replaceState(null, "", "/groups");
  return true;
}
captureInvitation();
// Following a link while already on /groups only changes the fragment.
window.addEventListener("hashchange", () => {
  if (captureInvitation()) location.reload();
});
function App() {
  if (["/dashboard", "/app", "/profile", "/orders", "/cart", "/overview", "/groups", "/explore"].includes(path)) {
    return <Dashboard />;
  }
  if (["/register", "/signup", "/login"].includes(path))
    return <Auth signup={path != "/login"} />;
  return <Landing />;
}
createRoot(document.getElementById("root")).render(<App />);
