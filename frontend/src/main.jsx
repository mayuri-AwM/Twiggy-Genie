import { useState } from "react";
import { createRoot } from "react-dom/client";
import { api } from "./api";
import { Brand, ProfileFields, fields } from "./shared";
import Dashboard from "./dashboard";
import "./styles.css";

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
            <img
              src="/images/harvest-bowl.jpg"
              alt="A colorful bowl of fresh vegetables and grains"
            />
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
      <footer className="site-footer">
        <div className="footer-grid">
          <div className="footer-brand">
            <Brand />
            <p>
              AI-powered meal discovery and ordering across Bengaluru, Pune,
              Mumbai, Delhi, Hyderabad, and Chennai.
            </p>
          </div>
          <div className="footer-col">
            <div className="eyebrow">CONTACT US</div>
            <p>Twiggy Genie Technologies Pvt. Ltd.</p>
            <p>42 Indiranagar 100 Feet Road, Bengaluru, Karnataka 560038</p>
            <p>
              <a href="tel:+918041230000">+91 80 4123 0000</a> ·{" "}
              <a href="mailto:support@twiggygenie.example">
                support@twiggygenie.example
              </a>
            </p>
            <small>Support hours: Daily, 9:00 AM – 11:00 PM IST</small>
          </div>
          <div className="footer-col">
            <div className="eyebrow">QUICK LINKS</div>
            <nav className="footer-links" aria-label="Footer navigation">
              <a href="/#how">How it works</a>
              <a href="/register">Create account</a>
              <a href="/login">Sign in</a>
            </nav>
          </div>
        </div>
        <div className="footer-bottom">
          <span>© 2026 Twiggy Genie · Bengaluru, India</span>
          <small>Sample contact details for demo use</small>
        </div>
      </footer>
    </>
  );
}
function Auth({ signup }) {
  const [error, E] = useState(""),
    [busy, B] = useState(false);
  return (
    <>
      <Header />
      <main className="auth">
        <div className="auth-card">
          <aside className="auth-media">
            <img src="/images/harvest-bowl.jpg" alt="Fresh vegetable bowl" />
          </aside>
          <form
            className="auth-form"
            onSubmit={async (e) => {
              e.preventDefault();
              const data = fields(e.currentTarget);
              B(true);
              E("");
              try {
                const r = await api(
                  signup ? "/auth/signup" : "/auth/login",
                  "POST",
                  data,
                );
                sessionStorage.clear();
                sessionStorage.setItem("session", r.token);
                location.assign("/dashboard");
              } catch (err) {
                E(err.message);
              } finally {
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
                : "Sign in to your kitchen."}
            </p>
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
        </div>
      </main>
    </>
  );
}
const path = location.pathname;
function App() {
  if (["/dashboard", "/app", "/profile", "/orders"].includes(path)) {
    if (!sessionStorage.getItem("session")) {
      location.replace("/login");
      return null;
    }
    return <Dashboard />;
  }
  if (["/register", "/signup", "/login"].includes(path))
    return <Auth signup={path != "/login"} />;
  return <Landing />;
}
createRoot(document.getElementById("root")).render(<App />);
