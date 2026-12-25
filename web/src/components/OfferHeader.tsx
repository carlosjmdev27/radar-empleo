import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type SyntheticEvent, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, errorText } from "../api/client";
import type { OfferDetail } from "../api/types";
import { isGeneralError, type OfferField, OfferFields, type OfferValues, toOfferInput } from "./OfferFields";

interface Props {
  offer: OfferDetail;
  onChange: () => Promise<unknown>;
}

const valuesOf = (o: OfferDetail): OfferValues => ({ title: o.title, company: o.company, url: o.url ?? "", description: o.description });
const button = "rounded border border-slate-300 px-3 py-1 hover:bg-slate-100 disabled:opacity-50";

function EditForm({ offer, onChange, onClose }: Props & { onClose: () => void }) {
  const [values, setValues] = useState(() => valuesOf(offer));
  const [titleMissing, setTitleMissing] = useState(false);
  const titleRef = useRef<HTMLInputElement>(null);
  useEffect(() => { titleRef.current?.focus(); }, []); // al abrir, el foco va al formulario
  const save = useMutation({
    mutationFn: () => api.updateOffer(offer.id, toOfferInput(values)),
    onSuccess: async () => { await onChange(); onClose(); },
  });
  const change = (field: OfferField, value: string) => {
    setValues((old) => ({ ...old, [field]: value }));
    if (field === "title") setTitleMissing(false);
    if (save.isError) save.reset();
  };
  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    if (values.title.trim() === "") { setTitleMissing(true); titleRef.current?.focus(); return; }
    if (!save.isPending) save.mutate();
  };
  return (
    <form aria-label="Editar oferta" onSubmit={submit} noValidate className="mb-6 max-w-2xl">
      <OfferFields values={values} onChange={change} error={save.error} titleMissing={titleMissing} titleRef={titleRef} />
      {isGeneralError(save.error) && <p role="alert" className="mb-4 text-sm text-red-700">{errorText(save.error)}</p>}
      <div className="flex gap-3">
        <button type="submit" disabled={save.isPending} className="rounded bg-slate-800 px-4 py-1.5 text-white hover:bg-slate-700 disabled:opacity-50">
          {save.isPending ? "Guardando…" : "Guardar cambios"}
        </button>
        <button type="button" disabled={save.isPending} onClick={onClose} className={button}>Cancelar</button>
      </div>
    </form>
  );
}

function DeleteButton({ offerId }: { offerId: string }) {
  const [confirming, setConfirming] = useState(false);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // La caché se limpia aquí (siempre); la navegación, en mutate() (solo si sigue en la página).
  const remove = useMutation({
    mutationFn: () => api.deleteOffer(offerId),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: ["offer", offerId] });
      return Promise.all([
        queryClient.invalidateQueries({ queryKey: ["offers"] }),
        queryClient.invalidateQueries({ queryKey: ["reminders"] }),
        queryClient.invalidateQueries({ queryKey: ["stats"] }),
      ]);
    },
  });
  // replace: con "Atrás" no se vuelve al detalle de una oferta que ya no existe.
  const confirm = () => { remove.mutate(undefined, { onSuccess: () => void navigate("/", { replace: true }) }); };
  return (
    <div>
      {confirming ? (
        <div role="group" aria-label="Confirmar borrado" className="flex flex-wrap items-center gap-2">
          <span className="text-sm">Se borrarán la oferta y sus recordatorios. ¿Seguro?</span>
          <button type="button" autoFocus disabled={remove.isPending} onClick={confirm}
            className="rounded bg-red-700 px-3 py-1 text-white hover:bg-red-800 disabled:opacity-50">
            {remove.isPending ? "Borrando…" : "Sí, borrar"}
          </button>
          <button type="button" disabled={remove.isPending} onClick={() => { setConfirming(false); remove.reset(); }} className={button}>No</button>
        </div>
      ) : (
        <button type="button" onClick={() => { setConfirming(true); }} className={button}>Borrar oferta</button>
      )}
      {remove.isError && <p role="alert" className="mt-2 text-sm text-red-700">{errorText(remove.error)}</p>}
    </div>
  );
}

/** Título, empresa, enlace y texto de la oferta, con Editar y Borrar. */
export function OfferHeader({ offer, onChange }: Props) {
  const [editing, setEditing] = useState(false);
  if (editing) return <EditForm offer={offer} onChange={onChange} onClose={() => { setEditing(false); }} />;
  return (
    <header className="mb-6">
      <h2 className="text-xl font-semibold wrap-anywhere">{offer.title}</h2>
      {offer.company && <p className="text-slate-600 wrap-anywhere">{offer.company}</p>}
      {offer.url && (
        <a href={offer.url} target="_blank" rel="noreferrer noopener" className="text-blue-800 hover:underline">
          Ver la oferta original ↗
        </a>
      )}
      <div className="my-3 flex flex-wrap items-start gap-3">
        <button type="button" onClick={() => { setEditing(true); }} className={button}>Editar</button>
        <DeleteButton offerId={offer.id} />
      </div>
      {offer.description && (
        <div className="max-h-80 overflow-y-auto rounded border border-slate-200 bg-white p-3 text-sm whitespace-pre-wrap wrap-anywhere">
          {offer.description}
        </div>
      )}
    </header>
  );
}
