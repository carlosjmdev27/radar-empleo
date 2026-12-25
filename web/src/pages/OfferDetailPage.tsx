import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { ApplicationPanel } from "../components/ApplicationPanel";
import { FitPanel } from "../components/FitPanel";
import { OfferHeader } from "../components/OfferHeader";
import { QueryState } from "../components/QueryState";
import { QuestionsPanel } from "../components/QuestionsPanel";
import { RequirementsEditor } from "../components/RequirementsEditor";

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mb-4 rounded border border-slate-200 bg-white p-4">
      <h3 className="mb-3 font-medium">{title}</h3>
      {children}
    </section>
  );
}

export function OfferDetailPage() {
  const { id = "" } = useParams();
  const queryClient = useQueryClient();
  const offer = useQuery({ queryKey: ["offer", id], queryFn: () => api.getOffer(id) });
  // Cualquier cambio puede mover el encaje, el estado de la lista, los recordatorios y las estadísticas.
  const refresh = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["offer", id] }),
      queryClient.invalidateQueries({ queryKey: ["offers"] }),
      queryClient.invalidateQueries({ queryKey: ["reminders"] }),
      queryClient.invalidateQueries({ queryKey: ["stats"] }),
    ]);

  return (
    <div>
      <Link to="/" className="mb-3 inline-block text-sm text-blue-800 hover:underline">
        <span aria-hidden="true">← </span>Volver a las ofertas
      </Link>
      <QueryState query={offer}>
        {(detail) => (
          <>
            {/* key: al pasar a otra oferta, el formulario de edición no conserva los datos de la anterior. */}
            <OfferHeader key={detail.id} offer={detail} onChange={refresh} />
            <Card title="Encaje con tu perfil">
              <FitPanel score={detail.fit.score} items={detail.fit.items} />
            </Card>
            <Card title="Requisitos">
              <RequirementsEditor offerId={detail.id} requirements={detail.requirements} onChange={refresh} />
            </Card>
            <Card title="Candidatura">
              <ApplicationPanel offerId={detail.id} application={detail.application} onChange={refresh} />
            </Card>
            <Card title="Preguntas de entrevista">
              <QuestionsPanel offerId={detail.id} questions={detail.questions} onChange={refresh} />
            </Card>
          </>
        )}
      </QueryState>
    </div>
  );
}
