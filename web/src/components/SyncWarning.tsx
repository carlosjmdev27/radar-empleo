import { useMutation } from "@tanstack/react-query";
import { api, errorText } from "../api/client";

/** Aviso de recordatorios sin sincronizar, con Reintentar y su resultado. */
export function SyncWarning({ onChange }: { onChange: () => Promise<unknown> }) {
  const retry = useMutation({ mutationFn: api.retryReminderSync, onSettled: onChange });
  // 200 con "failed" > 0: la petición fue bien pero el servicio sigue caído; hay que decirlo.
  const stillDown = retry.isSuccess && retry.data.failed > 0;
  return (
    <div role="status" className="mb-3 rounded border border-amber-300 bg-amber-50 p-3 text-amber-900">
      <p>Los recordatorios no están al día (el servicio no respondía).</p>
      <button type="button" disabled={retry.isPending} onClick={() => { retry.mutate(); }}
        className="mt-2 rounded bg-amber-700 px-3 py-1 text-white hover:bg-amber-800 disabled:opacity-50">
        {retry.isPending ? "Reintentando…" : "Reintentar"}
      </button>
      {stillDown && (
        <p role="alert" className="mt-2 text-sm">
          El servicio de recordatorios sigue sin responder. Prueba de nuevo en un momento.
        </p>
      )}
      {retry.isError && <p role="alert" className="mt-2 text-sm text-red-700">{errorText(retry.error)}</p>}
    </div>
  );
}
