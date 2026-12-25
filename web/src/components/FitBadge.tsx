/** Nota de encaje: verde desde 70, ámbar desde 40, rojo por debajo; sin nota, "Sin analizar". */
export function FitBadge({ score }: { score: number | null }) {
  if (score === null) {
    return <span className="rounded bg-slate-100 px-2 py-0.5 text-sm text-slate-600">Sin analizar</span>;
  }
  const color =
    score >= 70 ? "bg-green-100 text-green-800" : score >= 40 ? "bg-amber-100 text-amber-800" : "bg-red-100 text-red-800";
  return <span className={`rounded px-2 py-0.5 text-sm font-medium ${color}`}>{score} %</span>;
}
