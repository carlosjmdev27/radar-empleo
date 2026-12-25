import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { ApiError, api, errorText } from "../api/client";
import { useReminders } from "../api/queries";
import type { Reminder } from "../api/types";
import { QueryState } from "../components/QueryState";
import { formatDateTime } from "../texts";

const EMPTY_TEXT =
  "No tienes recordatorios pendientes. Se crean solos al enviar una candidatura o tener una entrevista.";

interface RowProps {
  reminder: Reminder;
  now: number;
  onDone: () => void;
}

function ReminderRow({ reminder, now, onDone }: RowProps) {
  const queryClient = useQueryClient();
  const done = useMutation({
    mutationFn: () => api.markReminderDone(reminder.id),
    onError: (error) =>
      // Ya no existe (se borró la oferta o se rehízo): la lista estaba desfasada, se vuelve a pedir.
      error instanceof ApiError && error.code === "REMINDER_NOT_FOUND"
        ? queryClient.invalidateQueries({ queryKey: ["reminders"] })
        : undefined,
    onSuccess: () => {
      onDone();
      // Desaparece en el acto; luego se vuelve a pedir la lista por si cambió algo más.
      queryClient.setQueryData<Reminder[]>(["reminders"], (list) => list?.filter((r) => r.id !== reminder.id));
      return queryClient.invalidateQueries({ queryKey: ["reminders"] });
    },
  });
  const overdue = Date.parse(reminder.due_at) < now;
  return (
    <li className="flex flex-wrap items-center gap-3 px-3 py-2">
      <div className="min-w-0 flex-1">
        <p className="wrap-anywhere">{reminder.title}</p>
        <p className="text-sm text-slate-600">
          vence el {formatDateTime(reminder.due_at)}
          {overdue && <span className="ml-2 rounded bg-red-100 px-1.5 py-0.5 text-xs font-medium text-red-800">Vencido</span>}
        </p>
        {done.isError && <p role="alert" className="text-sm text-red-700">{errorText(done.error)}</p>}
      </div>
      <button type="button" aria-label={`Hecho: ${reminder.title}`} disabled={done.isPending} onClick={() => { done.mutate(); }}
        className="rounded border border-slate-300 px-3 py-1 hover:bg-slate-100 disabled:opacity-50">
        Hecho
      </button>
    </li>
  );
}

export function RemindersPage() {
  const reminders = useReminders();
  const titleRef = useRef<HTMLHeadingElement>(null);
  const [notice, setNotice] = useState("");
  // La fila (y su botón con el foco) desaparece: el foco pasa al título y se anuncia el cambio.
  const onDone = () => { setNotice("Recordatorio marcado como hecho."); titleRef.current?.focus(); };
  // "Vencido" respecto al momento en que se cargó la lista (pintar no debe depender del reloj).
  const now = reminders.dataUpdatedAt;
  return (
    <div>
      <h2 ref={titleRef} tabIndex={-1} className="mb-4 text-xl font-semibold focus:outline-none">Recordatorios</h2>
      <p role="status" className="sr-only">{notice}</p>
      <QueryState query={reminders} empty={EMPTY_TEXT}>
        {(list) => (
          // La API ya los da ordenados por fecha y solo los pendientes.
          <ul className="divide-y divide-slate-200 rounded border border-slate-200 bg-white">
            {list.map((r) => <ReminderRow key={r.id} reminder={r} now={now} onDone={onDone} />)}
          </ul>
        )}
      </QueryState>
    </div>
  );
}
