import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type SyntheticEvent, useState } from "react";
import { api, errorText } from "../api/client";
import type { Level } from "../api/types";
import { LEVEL_LABEL } from "../texts";

// Mismo límite que la API (SKILL_NAME_MAX en offers-service/app/limits.py).
const NAME_MAX = 50;
const LEVELS: Level[] = [1, 2, 3];

/** Tras cambiar el perfil cambian el encaje de cada oferta (lista y detalle) y lo que te falta. */
export function useInvalidateProfile() {
  const client = useQueryClient();
  return () => Promise.all([
    client.invalidateQueries({ queryKey: ["skills"] }),
    client.invalidateQueries({ queryKey: ["offers"] }),
    client.invalidateQueries({ queryKey: ["offer"] }), // por prefijo: todos los detalles
    client.invalidateQueries({ queryKey: ["stats"] }),
  ]);
}

export function LevelSelect({ value, label, onChange, disabled }: {
  value: Level;
  label: string;
  onChange: (level: Level) => void;
  disabled?: boolean;
}) {
  return (
    <select
      aria-label={label}
      value={value}
      disabled={disabled}
      onChange={(event) => { onChange(Number(event.target.value) as Level); }}
      className="rounded border border-slate-300 bg-white px-2 py-1"
    >
      {LEVELS.map((level) => (
        <option key={level} value={level}>{LEVEL_LABEL[level]}</option>
      ))}
    </select>
  );
}

export function SkillForm() {
  const [name, setName] = useState("");
  const [level, setLevel] = useState<Level>(1);
  const [warning, setWarning] = useState<string | null>(null);
  const invalidate = useInvalidateProfile();
  const create = useMutation({
    mutationFn: api.createSkill,
    onSuccess: async () => {
      setName("");
      setLevel(1);
      await invalidate();
    },
  });

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed === "") {
      setWarning("Escribe el nombre de la habilidad");
      return;
    }
    setWarning(null);
    create.mutate({ name: trimmed, level });
  };

  const message = warning ?? (create.isError ? errorText(create.error) : null);
  return (
    <form aria-label="Añadir habilidad" onSubmit={submit} className="mb-6 rounded border border-slate-200 bg-white p-4">
      <h3 className="mb-3 font-medium">Añadir habilidad</h3>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col text-sm">
          Habilidad
          <input
            value={name}
            aria-invalid={message !== null}
            aria-describedby={message !== null ? "skill-form-error" : undefined}
            maxLength={NAME_MAX}
            placeholder="Por ejemplo, Python"
            onChange={(event) => { setName(event.target.value); }}
            className="mt-1 rounded border border-slate-300 px-2 py-1"
          />
        </label>
        <label className="flex flex-col text-sm">
          Nivel
          <span className="mt-1">
            <LevelSelect value={level} label="Nivel" onChange={setLevel} />
          </span>
        </label>
        <button
          type="submit"
          disabled={create.isPending}
          className="rounded bg-slate-800 px-4 py-1.5 text-white hover:bg-slate-700 disabled:opacity-50"
        >
          {create.isPending ? "Añadiendo…" : "Añadir"}
        </button>
      </div>
      {message !== null && (
        <p id="skill-form-error" role="alert" className="mt-2 text-sm text-red-700">{message}</p>
      )}
    </form>
  );
}
