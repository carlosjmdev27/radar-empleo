import type { ReactNode } from "react";
import { ApiError } from "../api/client";
import { UNKNOWN_ERROR_TEXT } from "../texts";

/** Lo que necesita de una consulta de TanStack Query (así se prueba sin ella). */
export interface QueryLike<T> {
  isPending: boolean;
  isError: boolean;
  error: Error | null;
  data: T | undefined;
  refetch: () => unknown;
}

interface Props<T> {
  query: QueryLike<T>;
  empty?: string;
  children: (data: T) => ReactNode;
}

const isEmpty = (data: unknown) => Array.isArray(data) && data.length === 0;

function ErrorBox({ error, onRetry }: { error: Error | null; onRetry: () => unknown }) {
  const message = error instanceof ApiError ? error.message : UNKNOWN_ERROR_TEXT;
  return (
    <div role="alert" className="mb-4 rounded border border-red-300 bg-red-50 p-4 text-red-800">
      <p>{message}</p>
      <button
        type="button"
        onClick={() => void onRetry()}
        className="mt-2 rounded bg-red-700 px-3 py-1 text-white hover:bg-red-800"
      >
        Reintentar
      </button>
    </div>
  );
}

/** Pinta "Cargando…", el error con Reintentar, el texto vacío o los datos. */
export function QueryState<T>({ query, empty, children }: Props<T>) {
  const { data } = query;
  // Si falla una recarga con datos ya cargados, se avisa encima sin borrar lo que se ve.
  const errorBox = query.isError ? <ErrorBox error={query.error} onRetry={query.refetch} /> : null;
  if (data === undefined) {
    return errorBox ?? <p className="text-slate-500">Cargando…</p>;
  }
  const content = empty !== undefined && isEmpty(data) ? <p className="text-slate-600">{empty}</p> : children(data);
  return (
    <>
      {errorBox}
      {content}
    </>
  );
}
