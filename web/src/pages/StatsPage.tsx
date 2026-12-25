import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Stats, Status } from "../api/types";
import { QueryState } from "../components/QueryState";
import { STATUS_LABEL } from "../texts";

// Cierto tanto si aún no hay ofertas analizadas como si tu perfil ya cubre todo lo que piden.
const EMPTY_TEXT =
  "Ahora no te falta nada de lo que piden tus ofertas analizadas. Cuando analices más, verás aquí qué te conviene aprender.";
const STATUSES = Object.keys(STATUS_LABEL) as Status[];
const MISSING_TITLE = "Lo que más te piden y no tienes";
const APPLICATIONS_TITLE = "Tus candidaturas";

const offersText = (n: number) => `en ${String(n)} ${n === 1 ? "oferta" : "ofertas"}`;
// Anchura relativa al más pedido; un decimal basta para que se vea la diferencia.
const barWidth = (n: number, max: number) => `${String(Math.round((n / max) * 1000) / 10)}%`;

function MissingList({ items }: { items: Stats["missing_requirements"] }) {
  if (items.length === 0) return <p className="text-slate-600">{EMPTY_TEXT}</p>;
  const max = Math.max(...items.map((i) => i.offers));
  return (
    <ul aria-label={MISSING_TITLE} className="space-y-2">
      {items.map((item) => (
        <li key={item.name}>
          <p className="wrap-anywhere text-sm">{item.name} · {offersText(item.offers)}</p>
          {/* La barra es decorativa: el número ya está en el texto. Barras con CSS, sin librería. */}
          <div aria-hidden="true" className="mt-1 h-2 rounded bg-slate-100">
            <div data-bar className="h-2 rounded bg-slate-600" style={{ width: barWidth(item.offers, max) }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

function ApplicationsList({ counts }: { counts: Stats["applications_by_status"] }) {
  return (
    <ul aria-label={APPLICATIONS_TITLE} className="grid grid-cols-2 gap-2 sm:grid-cols-5">
      {STATUSES.map((status) => (
        <li key={status} className="rounded border border-slate-200 p-3 text-center">
          <p className="text-2xl font-semibold">{counts[status]}</p>
          <p className="text-sm text-slate-600">{STATUS_LABEL[status]}</p>
        </li>
      ))}
    </ul>
  );
}

export function StatsPage() {
  const stats = useQuery({ queryKey: ["stats"], queryFn: api.getStats });
  return (
    <div>
      <h2 className="mb-4 text-xl font-semibold">Estadísticas</h2>
      <QueryState query={stats}>
        {(data) => (
          <>
            <section className="mb-4 rounded border border-slate-200 bg-white p-4">
              <h3 className="mb-3 font-medium">{MISSING_TITLE}</h3>
              <MissingList items={data.missing_requirements} />
            </section>
            <section className="rounded border border-slate-200 bg-white p-4">
              <h3 className="mb-3 font-medium">{APPLICATIONS_TITLE}</h3>
              <ApplicationsList counts={data.applications_by_status} />
            </section>
          </>
        )}
      </QueryState>
    </div>
  );
}
