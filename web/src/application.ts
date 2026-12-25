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

const pad = (n: number) => String(Math.abs(n)).padStart(2, "0");

/** "2027-01-14T10:00" (hora local de <input type="datetime-local">) → "2027-01-14T10:00:00+01:00". */
export function localToIso(value: string): string {
  const date = new Date(value);
  const offset = -date.getTimezoneOffset(); // minutos al este de UTC
  const sign = offset >= 0 ? "+" : "-";
  return `${value.slice(0, 16)}:00${sign}${pad(Math.trunc(offset / 60))}:${pad(offset % 60)}`;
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
