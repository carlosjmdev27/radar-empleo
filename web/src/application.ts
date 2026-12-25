// Lógica de la candidatura sin React: se prueba sola.
import type { FitItem, RequirementKind, Status } from "./api/types";

export interface Action {
  status: Status;
  label: string;
  needsDate?: boolean;
  /** Estado final (no se puede deshacer): texto del botón que lo confirma. */
  confirm?: string;
}

// Misma tabla que offers-service/app/core/applications.py: solo se ofrecen los cambios permitidos.
const ACTIONS: Record<Status, Action[]> = {
  saved: [
    { status: "sent", label: "Marcar como enviada" },
    { status: "rejected", label: "Descartar", confirm: "Sí, descartar" },
  ],
  sent: [
    { status: "interview", label: "Tengo entrevista", needsDate: true },
    { status: "rejected", label: "Descartar", confirm: "Sí, descartar" },
  ],
  interview: [
    { status: "interview", label: "Cambiar fecha de la entrevista", needsDate: true },
    { status: "offer_received", label: "Me han hecho una oferta", confirm: "Sí, confirmar" },
    { status: "rejected", label: "Descartar", confirm: "Sí, descartar" },
  ],
  offer_received: [],
  rejected: [],
};

export const nextActions = (status: Status): Action[] => ACTIONS[status];

/**
 * "2027-01-14T10:00" (hora local de <input type="datetime-local">) → "2027-01-14T09:00:00.000Z".
 * Lo convierte el propio navegador, también en el cambio de horario (una hora que no existe,
 * como las 02:30 del último domingo de marzo, se interpreta igual que la mostraría él).
 */
export function localToIso(value: string): string {
  return new Date(value).toISOString();
}

// Mismos pesos que offers-service/app/core/fit.py: obligatorio 2 puntos, deseable 1; a medias, la mitad.
const WEIGHT: Record<RequirementKind, number> = { required: 2, desirable: 1 };
const CREDIT = { met: 1, partial: 0.5, missing: 0 };

export function fitPoints(items: FitItem[]): { obtained: number; possible: number } {
  return items.reduce(
    (total, item) => ({
      obtained: total.obtained + WEIGHT[item.kind] * CREDIT[item.status],
      possible: total.possible + WEIGHT[item.kind],
    }),
    { obtained: 0, possible: 0 },
  );
}
