import { useMutation } from "@tanstack/react-query";
import { ApiError, api, errorText } from "../api/client";
import type { Question } from "../api/types";

interface Props {
  offerId: string;
  questions: Question[];
  onChange: () => Promise<unknown>;
}

/** Preguntas probables de entrevista; generarlas necesita la IA (apagada por defecto: coste 0).
 * El mismo código AI_UNAVAILABLE sirve para "apagada" y "falló", por eso la nota del coste va en condicional. */
export function QuestionsPanel({ offerId, questions, onChange }: Props) {
  const generate = useMutation({ mutationFn: () => api.generateQuestions(offerId), onSuccess: onChange });
  const aiOff = generate.error instanceof ApiError && generate.error.code === "AI_UNAVAILABLE";
  return (
    <div>
      {questions.length === 0 ? (
        <p className="mb-3 text-slate-600">Genera preguntas probables para preparar esta entrevista.</p>
      ) : (
        <ol className="mb-3 list-decimal space-y-2 pl-5">
          {questions.map((q) => (
            <li key={q.id}>
              <p className="wrap-anywhere">{q.question}</p>
              {q.hint !== null && (
                <details className="text-sm text-slate-600">
                  <summary className="cursor-pointer">Ver pista</summary>
                  <p className="wrap-anywhere">{q.hint}</p>
                </details>
              )}
            </li>
          ))}
        </ol>
      )}
      <button type="button" disabled={generate.isPending} onClick={() => { generate.mutate(); }}
        className="rounded border border-slate-300 px-3 py-1 hover:bg-slate-100 disabled:opacity-50">
        {generate.isPending ? "Generando…" : questions.length === 0 ? "Generar preguntas" : "Volver a generar"}
      </button>
      {generate.isError && (
        <div role="alert" className="mt-2 text-sm text-red-700">
          <p>{errorText(generate.error)}</p>
          {aiOff && <p className="text-slate-600">Si no la has activado: la IA viene apagada para que la app no tenga coste.</p>}
        </div>
      )}
    </div>
  );
}
