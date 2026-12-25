import type { Ref } from "react";
import { ApiError, type FieldError } from "../api/client";
import type { OfferInput } from "../api/types";
import { TextField } from "./TextField";

// Mismos límites que la API (offers-service/app/limits.py).
export const OFFER_LIMITS = { title: 200, company: 200, url: 500, description: 20_000 };
export type OfferField = keyof typeof OFFER_LIMITS;
export type OfferValues = Record<OfferField, string>;

export const fieldErrorsOf = (error: unknown): FieldError[] => (error instanceof ApiError ? error.fields : []);

/** Errores que no son de ningún campo del formulario (red, servidor…): se enseñan aparte. */
export const isGeneralError = (error: unknown) =>
  error !== null && !fieldErrorsOf(error).some((f) => f.field in OFFER_LIMITS);

/** Recorta los textos y convierte un enlace vacío en null, como espera la API. */
export function toOfferInput(values: OfferValues): OfferInput {
  const url = values.url.trim();
  return { title: values.title.trim(), company: values.company.trim(), url: url === "" ? null : url, description: values.description.trim() };
}

interface Props {
  values: OfferValues;
  onChange: (field: OfferField, value: string) => void;
  error: unknown;
  titleMissing: boolean;
  titleRef?: Ref<HTMLInputElement>;
}

/** Los cuatro campos de una oferta, con cada error de la API junto a su campo. */
export function OfferFields({ values, onChange, error, titleMissing, titleRef }: Props) {
  const fields = fieldErrorsOf(error);
  const fieldError = (field: OfferField) => fields.find((f) => f.field === field)?.message;
  const set = (field: OfferField) => (value: string) => { onChange(field, value); };
  return (
    <>
      <TextField label="Título" required inputRef={titleRef} value={values.title} onChange={set("title")}
        maxLength={OFFER_LIMITS.title} error={titleMissing ? "El título es obligatorio" : fieldError("title")} />
      <TextField label="Empresa" value={values.company} onChange={set("company")} maxLength={OFFER_LIMITS.company}
        error={fieldError("company")} />
      <TextField label="Enlace" type="url" value={values.url} onChange={set("url")} maxLength={OFFER_LIMITS.url}
        error={fieldError("url")} help="Opcional. La dirección de la oferta, empezando por https://" />
      <TextField label="Texto de la oferta" multiline value={values.description} onChange={set("description")}
        maxLength={OFFER_LIMITS.description} error={fieldError("description")}
        help="Pega aquí la oferta completa: de ahí salen los requisitos." />
    </>
  );
}
