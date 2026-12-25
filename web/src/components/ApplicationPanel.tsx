import { useMutation } from "@tanstack/react-query";
import { type SyntheticEvent, useId, useState } from "react";
import { api, errorText } from "../api/client";
import type { Application, ApplicationInput } from "../api/types";
import { type Action, localToIso, nextActions } from "../application";
import { formatDateTime, STATUS_LABEL } from "../texts";
import { SyncWarning } from "./SyncWarning";

interface Props {
  offerId: string;
  application: Application;
  onChange: () => Promise<unknown>;
}

const outline = "rounded border border-slate-300 px-3 py-1 hover:bg-slate-100 disabled:opacity-50";
const solid = "rounded bg-slate-800 px-3 py-1.5 text-white hover:bg-slate-700 disabled:opacity-50";

/** Estado, solo los cambios permitidos (los finales, con confirmación), fecha de entrevista e historial. */
export function ApplicationPanel({ offerId, application, onChange }: Props) {
  // Lo que se está preparando: una acción que pide fecha o una final que pide confirmación.
  const [pending, setPending] = useState<Action | null>(null);
  const [when, setWhen] = useState("");
  const errorId = useId();
  const change = useMutation({
    mutationFn: (input: ApplicationInput) => api.changeApplication(offerId, input),
    onSuccess: () => { setPending(null); setWhen(""); },
    onSettled: onChange,
  });
  const choose = (action: Action) => {
    change.reset();
    if (action.needsDate || action.confirm !== undefined) setPending(action);
    else { setPending(null); change.mutate({ status: action.status }); }
  };
  const cancel = () => { setPending(null); change.reset(); };
  const saveDate = (event: SyntheticEvent) => {
    event.preventDefault();
    if (when !== "" && pending !== null && !change.isPending) {
      change.mutate({ status: pending.status, interview_at: localToIso(when) });
    }
  };
  const error = change.isError ? errorText(change.error) : null;
  const dateError = error !== null && pending?.needsDate === true;

  return (
    <div>
      {application.reminder_sync === "pending" && <SyncWarning onChange={onChange} />}
      <p className="mb-2">
        Estado: <strong>{STATUS_LABEL[application.status]}</strong>
        {application.interview_at !== null && application.status === "interview" && (
          <> · entrevista el {formatDateTime(application.interview_at)}</>
        )}
      </p>
      <div className="mb-3 flex flex-wrap gap-2">
        {nextActions(application.status).map((action) => (
          <button key={action.label} type="button" disabled={change.isPending} onClick={() => { choose(action); }} className={outline}>
            {action.label}
          </button>
        ))}
      </div>
      {pending?.confirm !== undefined && (
        <div role="group" aria-label="Confirmar cambio de estado" className="mb-3 flex flex-wrap items-center gap-2">
          <span className="text-sm">Pasará a «{STATUS_LABEL[pending.status]}» y no se puede deshacer. ¿Seguro?</span>
          <button type="button" autoFocus disabled={change.isPending} onClick={() => { change.mutate({ status: pending.status }); }} className={solid}>
            {pending.confirm}
          </button>
          <button type="button" disabled={change.isPending} onClick={cancel} className={outline}>No</button>
        </div>
      )}
      {pending?.needsDate === true && (
        <form onSubmit={saveDate} className="mb-3 flex flex-wrap items-end gap-3">
          <label className="flex flex-col text-sm">
            Fecha y hora de la entrevista
            {/* max: el campo deja teclear años de 5 cifras, que la API no acepta. */}
            <input type="datetime-local" required autoFocus max="9999-12-31T23:59" value={when}
              onChange={(e) => { setWhen(e.target.value); }} aria-invalid={dateError}
              aria-describedby={dateError ? errorId : undefined} className="mt-1 rounded border border-slate-300 px-2 py-1" />
          </label>
          <button type="submit" disabled={change.isPending || when === ""} className={solid}>Guardar entrevista</button>
          <button type="button" disabled={change.isPending} onClick={cancel} className={outline}>Cancelar</button>
        </form>
      )}
      {error !== null && <p id={errorId} role="alert" className="mb-3 text-sm text-red-700">{error}</p>}
      <h4 className="mb-1 text-sm font-medium text-slate-600">Historial</h4>
      <ol className="text-sm text-slate-700">
        {application.history.map((h) => (
          <li key={`${h.status}-${h.changed_at}`}>{formatDateTime(h.changed_at)} · {STATUS_LABEL[h.status]}</li>
        ))}
      </ol>
    </div>
  );
}
