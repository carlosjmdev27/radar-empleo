import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type SyntheticEvent, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, errorText } from "../api/client";
import type { OfferInput } from "../api/types";
import { isGeneralError, type OfferField, OfferFields, type OfferValues, toOfferInput } from "../components/OfferFields";

const EMPTY: OfferValues = { title: "", company: "", url: "", description: "" };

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
  const titleRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // La invalidación va aquí (siempre); la navegación, en mutate(), que no corre si la persona
  // ya se fue a otra pantalla: así no se la saca de donde esté al terminar.
  const save = useMutation({
    mutationFn: createAndAnalyze,
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: ["offers"] }),
        queryClient.invalidateQueries({ queryKey: ["stats"] }),
      ]),
    onSettled: () => { sending.current = false; },
  });

  const change = (field: OfferField, value: string) => {
    setValues((old) => ({ ...old, [field]: value }));
    // Un aviso ya corregido no debe seguir a la vista.
    if (field === "title") setTitleMissing(false);
    if (save.isError) save.reset();
  };

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    if (sending.current) return;
    const input = toOfferInput(values);
    if (input.title === "") {
      save.reset();
      setTitleMissing(true);
      titleRef.current?.focus();
      return;
    }
    sending.current = true;
    save.mutate(input, { onSuccess: (id) => void navigate(`/ofertas/${id}`) });
  };

  return (
    <section className="max-w-2xl">
      <h2 className="mb-4 text-xl font-semibold">Nueva oferta</h2>
      <form aria-label="Nueva oferta" onSubmit={submit} noValidate>
        <OfferFields values={values} onChange={change} error={save.error} titleMissing={titleMissing} titleRef={titleRef} />
        {isGeneralError(save.error) && <p role="alert" className="mb-4 text-sm text-red-700">{errorText(save.error)}</p>}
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
