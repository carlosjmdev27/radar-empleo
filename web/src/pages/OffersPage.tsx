import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { OfferSummary } from "../api/types";
import { FitBadge } from "../components/FitBadge";
import { QueryState } from "../components/QueryState";
import { STATUS_LABEL } from "../texts";

function OffersTable({ offers }: { offers: OfferSummary[] }) {
  return (
    <div className="overflow-x-auto rounded border border-slate-200 bg-white">
      <table className="w-full text-left">
        <thead className="border-b border-slate-200 bg-slate-50 text-sm text-slate-600">
          <tr>
            <th className="px-4 py-2 font-medium">Oferta</th>
            <th className="px-4 py-2 font-medium">Empresa</th>
            <th className="px-4 py-2 font-medium">Encaje</th>
            <th className="px-4 py-2 font-medium">Estado</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200">
          {offers.map((offer) => (
            <tr key={offer.id} className="hover:bg-slate-50">
              <td className="max-w-xs px-4 py-2 wrap-anywhere">
                <Link to={`/ofertas/${offer.id}`} className="font-medium text-blue-800 hover:underline">
                  {offer.title}
                </Link>
              </td>
              <td className="max-w-xs px-4 py-2 wrap-anywhere text-slate-700">{offer.company || "—"}</td>
              <td className="px-4 py-2"><FitBadge score={offer.fit_score} /></td>
              <td className="px-4 py-2">{STATUS_LABEL[offer.status]}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function OffersPage() {
  const offers = useQuery({ queryKey: ["offers"], queryFn: api.listOffers });
  return (
    <section>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold">Ofertas</h2>
        <Link to="/ofertas/nueva" className="rounded bg-slate-800 px-4 py-1.5 text-white hover:bg-slate-700">
          + Nueva oferta
        </Link>
      </div>
      <QueryState query={offers} empty="Aún no tienes ofertas. Pega la primera y verás cuánto encajas.">
        {(list) => <OffersTable offers={list} />}
      </QueryState>
    </section>
  );
}
