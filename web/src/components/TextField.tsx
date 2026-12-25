import { type Ref, useId } from "react";

interface Props {
  label: string;
  value: string;
  onChange: (value: string) => void;
  maxLength: number;
  error?: string;
  help?: string;
  multiline?: boolean;
  required?: boolean;
  type?: "text" | "url";
  inputRef?: Ref<HTMLInputElement>;
}

const formatCount = (n: number) => n.toLocaleString("es-ES");

/** Campo con su etiqueta, ayuda, aviso de máximo y error enlazados (aria-describedby). */
export function TextField({ label, value, onChange, maxLength, error, help, multiline, required, type = "text", inputRef }: Props) {
  const id = useId();
  // maxLength recorta lo que se pega sin decir nada: se avisa para que no se pierda texto sin saberlo.
  const full = value.length >= maxLength;
  const notes = [
    help !== undefined ? `${id}-help` : null,
    full ? `${id}-max` : null,
    error !== undefined ? `${id}-error` : null,
  ].filter((note) => note !== null);
  const common = {
    id,
    value,
    maxLength,
    required,
    "aria-invalid": error !== undefined,
    "aria-describedby": notes.length > 0 ? notes.join(" ") : undefined,
    className: "mt-1 w-full rounded border border-slate-300 px-2 py-1",
  };
  return (
    <div className="mb-4">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
        {required && <span className="text-red-700"> (obligatorio)</span>}
      </label>
      {multiline ? (
        <textarea {...common} rows={12} onChange={(event) => { onChange(event.target.value); }} />
      ) : (
        <input {...common} ref={inputRef} type={type} onChange={(event) => { onChange(event.target.value); }} />
      )}
      {help !== undefined && <p id={`${id}-help`} className="mt-1 text-sm text-slate-500">{help}</p>}
      {full && (
        <p id={`${id}-max`} className="mt-1 text-sm text-amber-800">
          Has llegado al máximo de {formatCount(maxLength)} caracteres
        </p>
      )}
      {error !== undefined && <p id={`${id}-error`} role="alert" className="mt-1 text-sm text-red-700">{error}</p>}
    </div>
  );
}
