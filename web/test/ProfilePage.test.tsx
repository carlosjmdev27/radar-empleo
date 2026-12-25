import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { Skill } from "../src/api/types";
import { ProfilePage } from "../src/pages/ProfilePage";
import { type Call, fail, fakeServer, ok } from "./fakeServer";
import { renderPage } from "./render";

/** Servidor de habilidades en memoria, con la misma regla de duplicados que la API. */
function skillsServer(initial: Skill[] = [], failing: { method?: string } = {}) {
  let skills = [...initial];
  return fakeServer((call: Call) => {
    const body = call.body as { name?: string; level?: 1 | 2 | 3 } | undefined;
    if (call.method === "GET") return ok(skills);
    if (call.method === failing.method) return fail(503, "SIMULATED", `Falló ${call.method}`);
    if (call.method === "POST") {
      if (skills.some((s) => s.name === body?.name?.toLowerCase())) {
        return fail(422, "SKILL_ALREADY_EXISTS", `Ya tienes la habilidad '${body?.name?.toLowerCase() ?? ""}'`);
      }
      const skill: Skill = { id: `id-${String(skills.length + 1)}`, name: body?.name?.toLowerCase() ?? "", level: body?.level ?? 1 };
      skills.push(skill);
      return ok(skill, 201);
    }
    const id = call.path.split("/").pop();
    if (call.method === "PATCH") {
      skills = skills.map((s) => (s.id === id ? { ...s, level: body?.level ?? s.level } : s));
      return ok(skills.find((s) => s.id === id));
    }
    skills = skills.filter((s) => s.id !== id);
    return { status: 204 };
  });
}

const PYTHON: Skill = { id: "s1", name: "python", level: 1 };

describe("Mi perfil", () => {
  it("sin habilidades explica para qué sirven", async () => {
    skillsServer();
    renderPage(<ProfilePage />);
    expect(await screen.findByText("Añade tus habilidades para saber cuánto encajas con cada oferta.")).toBeDefined();
  });

  it("añadir Python en Avanzado lo envía y aparece en la lista", async () => {
    const calls = skillsServer();
    renderPage(<ProfilePage />);
    await userEvent.type(await screen.findByLabelText("Habilidad"), "Python");
    await userEvent.selectOptions(screen.getByLabelText("Nivel"), "Avanzado");
    await userEvent.click(screen.getByRole("button", { name: "Añadir" }));
    expect(calls).toContainEqual({ method: "POST", path: "/api/skills", body: { name: "Python", level: 3 } });
    expect(await screen.findByText("python")).toBeDefined();
    expect(screen.getByLabelText<HTMLInputElement>("Habilidad").value).toBe("");
  });

  it("un duplicado muestra el mensaje de la API junto al formulario", async () => {
    skillsServer([PYTHON]);
    renderPage(<ProfilePage />);
    await userEvent.type(await screen.findByLabelText("Habilidad"), "Python");
    await userEvent.click(screen.getByRole("button", { name: "Añadir" }));
    const form = screen.getByRole("form", { name: "Añadir habilidad" });
    expect(await within(form).findByText("Ya tienes la habilidad 'python'")).toBeDefined();
  });

  it("un nombre vacío no se envía y se avisa", async () => {
    const calls = skillsServer();
    renderPage(<ProfilePage />);
    await userEvent.type(await screen.findByLabelText("Habilidad"), "   ");
    await userEvent.click(screen.getByRole("button", { name: "Añadir" }));
    expect(screen.getByText("Escribe el nombre de la habilidad")).toBeDefined();
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(0);
  });

  it("cambiar el nivel guarda con PATCH", async () => {
    const calls = skillsServer([PYTHON]);
    renderPage(<ProfilePage />);
    await userEvent.selectOptions(await screen.findByLabelText("Nivel de python"), "Intermedio");
    expect(calls).toContainEqual({ method: "PATCH", path: "/api/skills/s1", body: { level: 2 } });
  });

  it("Quitar la borra con DELETE y desaparece", async () => {
    const calls = skillsServer([PYTHON]);
    renderPage(<ProfilePage />);
    await userEvent.click(await screen.findByRole("button", { name: "Quitar python" }));
    expect(calls).toContainEqual({ method: "DELETE", path: "/api/skills/s1", body: undefined });
    expect(await screen.findByText("Añade tus habilidades para saber cuánto encajas con cada oferta.")).toBeDefined();
  });

  it("si falla el cambio de nivel, avisa en la fila y el selector vuelve al valor guardado", async () => {
    skillsServer([PYTHON], { method: "PATCH" });
    renderPage(<ProfilePage />);
    const select = await screen.findByLabelText<HTMLSelectElement>("Nivel de python");
    await userEvent.selectOptions(select, "Avanzado");
    expect(await screen.findByText("Falló PATCH")).toBeDefined();
    expect(select.value).toBe("1");
  });

  it("un error antiguo desaparece cuando la siguiente operación sale bien", async () => {
    const failing: { method?: string } = { method: "DELETE" };
    skillsServer([PYTHON], failing);
    renderPage(<ProfilePage />);
    await userEvent.click(await screen.findByRole("button", { name: "Quitar python" }));
    expect(await screen.findByText("Falló DELETE")).toBeDefined();
    failing.method = undefined;
    await userEvent.selectOptions(screen.getByLabelText("Nivel de python"), "Intermedio");
    await waitFor(() => { expect(screen.queryByText("Falló DELETE")).toBeNull(); });
  });

  it("el selector no se bloquea mientras guarda (se puede seguir usando con teclado)", async () => {
    skillsServer([PYTHON]);
    renderPage(<ProfilePage />);
    const select = await screen.findByLabelText<HTMLSelectElement>("Nivel de python");
    await userEvent.selectOptions(select, "Intermedio");
    expect(select.disabled).toBe(false);
    expect(select.value).toBe("2");
  });

  it("añadir una habilidad invalida también las ofertas (cambia el encaje)", async () => {
    skillsServer();
    const { client } = renderPage(<ProfilePage />);
    client.setQueryData(["offers"], []);
    await userEvent.type(await screen.findByLabelText("Habilidad"), "Python");
    await userEvent.click(screen.getByRole("button", { name: "Añadir" }));
    await waitFor(() => { expect(client.getQueryState(["offers"])?.isInvalidated).toBe(true); });
  });

  it("el aviso del formulario queda asociado al campo", async () => {
    skillsServer();
    renderPage(<ProfilePage />);
    const input = await screen.findByLabelText("Habilidad");
    await userEvent.click(screen.getByRole("button", { name: "Añadir" }));
    expect(input.getAttribute("aria-invalid")).toBe("true");
    const describedBy = input.getAttribute("aria-describedby") ?? "";
    expect(document.getElementById(describedBy)?.textContent).toBe("Escribe el nombre de la habilidad");
  });

  it("cambiar el perfil marca como caducados el encaje de cada oferta y las estadísticas", async () => {
    skillsServer();
    const { client } = renderPage(<ProfilePage />);
    client.setQueryData(["offer", "o1"], {});
    client.setQueryData(["stats"], {});
    await userEvent.type(await screen.findByLabelText("Habilidad"), "Python");
    await userEvent.click(screen.getByRole("button", { name: "Añadir" }));
    await waitFor(() => { expect(client.getQueryState(["offer", "o1"])?.isInvalidated).toBe(true); });
    expect(client.getQueryState(["stats"])?.isInvalidated).toBe(true);
  });
});
