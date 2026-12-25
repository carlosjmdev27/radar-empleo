import type { FitItem, FitStatus, RequirementKind } from "../api/types";
import { fitPoints } from "../application";
import { FIT_LABEL, KIND_LABEL } from "../texts";
import { FitBadge } from "./FitBadge";

const ICON: Record<FitStatus, string> = { met: "✓", partial: "~", missing: "✗" };
const CHIP: Record<FitStatus, string> = {
  met: "bg-green-100 text-green-800",
  partial: "bg-amber-100 text-amber-800",
  missing: "bg-red-100 text-red-800",
};
const KINDS: RequirementKind[] = ["required", "desirable"];
const points = (n: number) => n.toLocaleString("es-ES");

function Chips({ kind, items }: { kind: RequirementKind; items: FitItem[] }) {
  if (items.length === 0) return null;
  return (
    <div className="mb-3">
      <h4 className="mb-1 text-sm font-medium text-slate-600">{KIND_LABEL[kind]}</h4>
      <ul aria-label={KIND_LABEL[kind]} className="flex flex-wrap gap-2">
        {items.map((item) => (
          <li key={item.name} title={FIT_LABEL[item.status]} className={`rounded px-2 py-0.5 text-sm wrap-anywhere ${CHIP[item.status]}`}>
            <span aria-hidden="true">{ICON[item.status]} </span>
            {item.name}
            <span className="sr-only"> ({FIT_LABEL[item.status]})</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Nota, frase de puntos y requisitos agrupados con ✓ / ~ / ✗. */
export function FitPanel({ score, items }: { score: number | null; items: FitItem[] }) {
  if (score === null || items.length === 0) {
    return <p className="text-slate-600">Analiza la oferta para ver qué pide.</p>;
  }
  const { obtained, possible } = fitPoints(items);
  return (
    <div>
      <div className="mb-3 flex items-center gap-3">
        <span className="text-2xl"><FitBadge score={score} /></span>
        <span className="text-slate-700">Cumples {points(obtained)} de {points(possible)} puntos</span>
      </div>
      {KINDS.map((kind) => <Chips key={kind} kind={kind} items={items.filter((i) => i.kind === kind)} />)}
      <p className="text-sm text-slate-500">
        ✓ {FIT_LABEL.met} · ~ {FIT_LABEL.partial} · ✗ {FIT_LABEL.missing}
      </p>
    </div>
  );
}
