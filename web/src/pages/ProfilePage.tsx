import { useMutation, useQuery } from "@tanstack/react-query";
import { api, errorText } from "../api/client";
import type { Skill } from "../api/types";
import { QueryState } from "../components/QueryState";
import { LevelSelect, SkillForm, useInvalidateProfile } from "../components/SkillForm";

function SkillRow({ skill }: { skill: Skill }) {
  const invalidate = useInvalidateProfile();
  // scope: los cambios de una misma habilidad se envían de uno en uno y en orden.
  const update = useMutation({
    mutationFn: (level: Skill["level"]) => api.updateSkill(skill.id, { level }),
    onSettled: invalidate,
    scope: { id: skill.id },
  });
  const remove = useMutation({ mutationFn: () => api.deleteSkill(skill.id), onSettled: invalidate });
  // Solo cuenta el error de la última operación: uno antiguo no debe seguir a la vista.
  const failed = update.isError ? update.error : remove.isError ? remove.error : null;

  return (
    <li className="flex flex-wrap items-center gap-3 py-2">
      <span className="min-w-32 flex-1 font-medium break-words">{skill.name}</span>
      {/* Mientras guarda muestra lo elegido; si falla, vuelve solo al valor guardado. No se
          desactiva: con teclado cada flecha es un cambio y perder el foco obligaría a volver. */}
      <LevelSelect
        value={update.isPending ? update.variables : skill.level}
        label={`Nivel de ${skill.name}`}
        disabled={remove.isPending}
        onChange={(level) => {
          remove.reset();
          update.mutate(level);
        }}
      />
      <button
        type="button"
        aria-label={`Quitar ${skill.name}`}
        disabled={remove.isPending}
        onClick={() => {
          update.reset();
          remove.mutate();
        }}
        className="rounded border border-slate-300 px-3 py-1 hover:bg-slate-100 disabled:opacity-50"
      >
        Quitar
      </button>
      {failed !== null && <p role="alert" className="w-full text-sm text-red-700">{errorText(failed)}</p>}
    </li>
  );
}

export function ProfilePage() {
  const skills = useQuery({ queryKey: ["skills"], queryFn: api.listSkills });
  return (
    <section>
      <h2 className="mb-1 text-xl font-semibold">Mi perfil</h2>
      <p className="mb-4 text-slate-600">Tus habilidades y su nivel. Se usan para calcular el encaje con cada oferta.</p>
      <SkillForm />
      <QueryState query={skills} empty="Añade tus habilidades para saber cuánto encajas con cada oferta.">
        {(list) => (
          <ul className="divide-y divide-slate-200 rounded border border-slate-200 bg-white px-4">
            {list.map((skill) => <SkillRow key={skill.id} skill={skill} />)}
          </ul>
        )}
      </QueryState>
    </section>
  );
}
