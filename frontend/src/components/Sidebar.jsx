import { useState } from "react";
import { Brand } from "../shared";

export const routes = {
  Overview: "/overview",
  Genie: "/dashboard",
  Explore: "/explore",
  "Group Orders": "/groups",
  Orders: "/orders",
  Cart: "/cart",
  Profile: "/profile",
};

const icons = {
  Overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  Genie: "M3 5Q3 3 5 3H19Q21 3 21 5V15Q21 17 19 17H10L4 21V17H3Z M8 10h8 M12 6v8",
  Explore: "M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0 M16 16l6 6",
  "Group Orders": "M14 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M2 21v-2q0-5 8-5t8 5v2 M17 4q6 4 0 8 M19 15q4 1 3 6",
  Orders: "M5 3h14v18l-4-2-3 2-3-2-4 2z M9 8h6 M9 12h6",
  Cart: "M3 4h2l2.4 10.2a1 1 0 0 0 1 .8h8.9a1 1 0 0 0 1-.8L20 7H6 M9 20a1 1 0 1 0 0-2 1 1 0 0 0 0 2 M17 20a1 1 0 1 0 0-2 1 1 0 0 0 0 2",
  Profile: "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M4 21q0-7 8-7t8 7z",
  Exit: "M10 4H4v16h6 M9 12h12 M16 7l5 5-5 5",
};

function Icon({ name }) {
  return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={icons[name]} />
  </svg>;
}

export default function Sidebar({ tab, select, city, logout, busy, cartCount = 0 }) {
  const [open, setOpen] = useState(false);
  return <aside className="kitchen-rail">
    <div className="rail-heading"><Brand />
      <button aria-expanded={open} aria-controls="kitchen-navigation" onClick={() => setOpen(!open)}>
        {open ? "Close" : "Menu"} ☰
      </button>
    </div>
    <nav id="kitchen-navigation" aria-label="Kitchen" className={open ? "expanded" : ""}>
      {Object.keys(routes).map(name => <button key={name}
        aria-current={name === tab ? "page" : undefined}
        onClick={() => { select(name); setOpen(false); }}>
        <Icon name={name} />
        <span className="rail-label">{name === "Genie" ? "Genie Chat" : name}</span>
        {name === "Cart" && cartCount > 0 && (
          <span className="cart-badge" aria-label={`${cartCount} items in cart`}>{cartCount}</span>
        )}
      </button>)}
      <div className="rail-account"><span className="dot" />{city}</div>
      <button disabled={busy} onClick={logout}><Icon name="Exit" />Sign out</button>
    </nav>
  </aside>;
}
