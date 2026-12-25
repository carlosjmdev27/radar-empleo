import { NavLink, Outlet } from "react-router-dom";

const LINKS = [
  { to: "/", label: "Ofertas" },
  { to: "/perfil", label: "Mi perfil" },
  { to: "/recordatorios", label: "Recordatorios" },
  { to: "/estadisticas", label: "Estadísticas" },
];

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `rounded px-3 py-1 ${isActive ? "bg-white text-slate-900" : "text-slate-200 hover:bg-slate-700"}`;

export function Layout() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="bg-slate-800">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center gap-4 px-4 py-3">
          <h1 className="text-lg font-semibold text-white">Radar de empleo</h1>
          <nav className="flex flex-wrap gap-1" aria-label="Secciones">
            {LINKS.map((link) => (
              <NavLink key={link.to} to={link.to} end={link.to === "/"} className={linkClass}>
                {link.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-4xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  );
}
