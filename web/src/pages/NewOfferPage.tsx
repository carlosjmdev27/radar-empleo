import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type SyntheticEvent, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError, errorText } from "../api/client";
import type { OfferInput } from "../api/types";
import { TextField } from "../components/TextField";

// Mismos límites que la API (offers-service/app/limits.py).
const LIMITS = { title: 200, company: 200, url: 500, description: 20_000 };
type Field = keyof typeof LIMITS;
const EMPTY: Record<Field, string> = { title: "", company: "", url: "", description: "" };

/** Crea la oferta y, si tiene texto, la analiza. Devuelve el id para abrir su detalle. */
async function createAndAnalyze(input: OfferInput): Promise<string> {
  const offer = await api.createOffer(input);
  if (input.description) {
    try {
      await api.analyzeOffer(offer.id);
    } catch {
      // La oferta ya está guardada: en su detalle se ve "Sin analizar" y se puede reintentar.
    }
  }
  return offer.id;
}

export function NewOfferPage() {
  const [values, setValues] = useState(EMPTY);
  const [titleMissing, setTitleMissing] = useState(false);
  const sending = useRef(false); // frena el segundo clic antes de que el botón se pinte desactivado
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const titleRef = useRef<HTMLInputElement>(null);
  // La invalidación va aquí (siempre); la navegación, en mutate(), que no corre si la persona
  // ya se fue a otra pantalla: así no se la saca de donde esté al terminar.
  const save = useMutation({
    mutationFn: createAndAnalyze,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["offers"] }),
    onSettled: () => { sending.current = false; },
  });

  const fields = save.error instanceof ApiError ? save.error.fields : [];
  const fieldError = (field: Field) => fields.find((f) => f.field === field)?.message;
  const general = save.isError && !fields.some((f) => f.field in LIMITS) ? errorText(save.error) : null;
  const set = (field: Field) => (value: string) => {
    setValues((old) => ({ ...old, [field]: value }));
    // Un aviso ya corregido no debe seguir a la vista.
    if (field === "title") setTitleMissing(false);
    if (save.isError) save.reset();
  };

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    if (sending.current) return;
    const title = values.title.trim();
    if (title === "") {
      save.reset();
      setTitleMissing(true);
      titleRef.current?.focus();
      return;
    }
    sending.current = true;
    const url = values.url.trim();
    const input = { title, company: values.company.trim(), url: url === "" ? null : url, description: values.description.trim() };
    save.mutate(input, { onSuccess: (id) => void navigate(`/ofertas/${id}`) });
  };

  return (
    <section className="max-w-2xl">
      <h2 className="mb-4 text-xl font-semibold">Nueva oferta</h2>
      <form aria-label="Nueva oferta" onSubmit={submit} noValidate>
        <TextField label="Título" required inputRef={titleRef} value={values.title} onChange={set("title")}
          maxLength={LIMITS.title} error={titleMissing ? "El título es obligatorio" : fieldError("title")} />
        <TextField label="Empresa" value={values.company} onChange={set("company")} maxLength={LIMITS.company}
          error={fieldError("company")} />
        <TextField label="Enlace" type="url" value={values.url} onChange={set("url")} maxLength={LIMITS.url}
          error={fieldError("url")} help="Opcional. La dirección de la oferta, empezando por https://" />
        <TextField label="Texto de la oferta" multiline value={values.description} onChange={set("description")}
          maxLength={LIMITS.description} error={fieldError("description")}
          help="Pega aquí la oferta completa: de ahí salen los requisitos." />
        {general !== null && <p role="alert" className="mb-4 text-sm text-red-700">{general}</p>}
        <div className="flex gap-3">
          <button type="submit" disabled={save.isPending}
            className="rounded bg-slate-800 px-4 py-1.5 text-white hover:bg-slate-700 disabled:opacity-50">
            {save.isPending ? "Guardando…" : "Guardar y analizar"}
          </button>
          {!save.isPending && (
            <Link to="/" className="rounded border border-slate-300 px-4 py-1.5 hover:bg-slate-100">Cancelar</Link>
          )}
        </div>
      </form>
    </section>
  );
}
