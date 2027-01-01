import { useEffect } from "react";
import { NavLink, Outlet, useLocation } from "react-router";
import { Icon } from "./Icon";

const LINKS = [
  ["/", "bulb", "Lamps"],
  ["/scenes", "scenes", "Scenes"],
  ["/gradients", "gradient", "Gradients"],
  ["/schedules", "clock", "Schedules"],
  ["/setup", "setup", "Setup"],
] as const;

export function Layout() {
  const { pathname } = useLocation();
  useEffect(() => {
    // Newer browsers return a promise here, which must not become the cleanup function.
    void window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <>
      <header className="nav glass">
        <span className="brand">Lumos</span>
        <nav aria-label="Main">
          {LINKS.map(([to, icon, label]) => (
            <NavLink key={to} to={to} end={to === "/"}>
              <Icon name={icon} />
              {label}
            </NavLink>
          ))}
        </nav>
      </header>
      <main className="page">
        <Outlet />
      </main>
    </>
  );
}
