import { useMutation } from "@tanstack/react-query";
import { type SyntheticEvent, useState } from "react";
import { api, errorText } from "../api/client";
import type { Requirement, RequirementKind } from "../api/types";
import { KIND_LABEL, SOURCE_LABEL } from "../texts";

const NAME_MAX = 50; // SKILL_NAME_MAX en offers-service/app/limits.py

interface Props {
  offerId: string;
  requirements: Requirement[];
  onChange: () => Promise<unknown>;
}

/** Analizar de nuevo, añadir un requisito a mano y quitar uno. */
export function RequirementsEditor({ offerId, requirements, onChange }: Props) {
  const [name, setName] = useState("");
  const [kind, setKind] = useState<RequirementKind>("required");
  const analyze = useMutation({ mutationFn: () => api.analyzeOffer(offerId), onSettled: onChange });
  const add = useMutation({
    mutationFn: () => api.addRequirement(offerId, { name: name.trim(), kind }),
    onSuccess: () => { setName(""); },
    onSettled: onChange,
  });
  const remove = useMutation({ mutationFn: (id: string) => api.removeRequirement(offerId, id), onSettled: onChange });
  const failed = [analyze, add, remove].find((m) => m.isError)?.error;
  const busy = analyze.isPending || add.isPending || remove.isPending;
  // Antes de cada operación se borra el resultado de las demás: un error viejo no debe seguir a la vista.
  const resetAll = () => { analyze.reset(); add.reset(); remove.reset(); };

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    if (name.trim() !== "" && !busy) { resetAll(); add.mutate(); }
  };

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <button type="button" disabled={busy} onClick={() => { resetAll(); analyze.mutate(); }}
          className="rounded border border-slate-300 px-3 py-1 hover:bg-slate-100 disabled:opacity-50">
          {analyze.isPending ? "Analizando…" : "Analizar de nuevo"}
        </button>
        {analyze.data && <span className="text-sm text-slate-600">Analizado {SOURCE_LABEL[analyze.data.source]}</span>}
      </div>
      {requirements.length > 0 && (
        <ul className="mb-3 divide-y divide-slate-200 rounded border border-slate-200">
          {requirements.map((r) => (
            <li key={r.id} className="flex items-center gap-3 px-3 py-1.5">
              <span className="flex-1 wrap-anywhere">{r.name}</span>
              <span className="text-sm text-slate-500">{KIND_LABEL[r.kind]} · {SOURCE_LABEL[r.source]}</span>
              <button type="button" aria-label={`Quitar requisito ${r.name}`} disabled={busy}
                onClick={() => { resetAll(); remove.mutate(r.id); }}
                className="rounded border border-slate-300 px-2 py-0.5 text-sm hover:bg-slate-100 disabled:opacity-50">
                Quitar
              </button>
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col text-sm">
          Requisito
          <input value={name} maxLength={NAME_MAX} onChange={(e) => { setName(e.target.value); }}
            className="mt-1 rounded border border-slate-300 px-2 py-1" />
        </label>
        <label className="flex flex-col text-sm">
          Tipo
          <select value={kind} onChange={(e) => { setKind(e.target.value as RequirementKind); }}
            className="mt-1 rounded border border-slate-300 bg-white px-2 py-1">
            <option value="required">{KIND_LABEL.required}</option>
            <option value="desirable">{KIND_LABEL.desirable}</option>
          </select>
        </label>
        <button type="submit" disabled={busy || name.trim() === ""}
          className="rounded bg-slate-800 px-3 py-1.5 text-white hover:bg-slate-700 disabled:opacity-50">
          Añadir requisito
        </button>
      </form>
      {failed !== undefined && <p role="alert" className="mt-2 text-sm text-red-700">{errorText(failed)}</p>}
    </div>
  );
}
