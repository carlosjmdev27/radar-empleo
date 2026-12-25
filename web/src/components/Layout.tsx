import { NavLink, Outlet } from "react-router-dom";
import { useReminders } from "../api/queries";

const LINKS = [
  { to: "/", label: "Ofertas" },
  { to: "/perfil", label: "Mi perfil" },
  { to: "/recordatorios", label: "Recordatorios" },
  { to: "/estadisticas", label: "Estadísticas" },
];

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `rounded px-3 py-1 ${isActive ? "bg-white text-slate-900" : "text-slate-200 hover:bg-slate-700"}`;

export function Layout() {
  // Si la consulta falla, el enlace sale sin número; el resto de la app sigue igual.
  // TanStack conserva los datos viejos si falla una recarga: con error, sin número (podría estar desfasado).
  const reminders = useReminders();
  const pending = reminders.isError ? 0 : (reminders.data?.length ?? 0);
  const label = (link: (typeof LINKS)[number]) =>
    link.to === "/recordatorios" && pending > 0 ? `${link.label} (${String(pending)})` : link.label;
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="bg-slate-800">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center gap-4 px-4 py-3">
          <h1 className="text-lg font-semibold text-white">Radar de empleo</h1>
          <nav className="flex flex-wrap gap-1" aria-label="Secciones">
            {LINKS.map((link) => (
              <NavLink key={link.to} to={link.to} end={link.to === "/"} className={linkClass}>
                {label(link)}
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
