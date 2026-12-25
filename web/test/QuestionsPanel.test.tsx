import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { QuestionsPanel } from "../src/components/QuestionsPanel";
import { fail, fakeServer, ok } from "./fakeServer";
import { renderPage } from "./render";

const question = { id: "q1", question: "¿Cómo diseñarías una API REST?", hint: "Habla de recursos y códigos de estado" };

describe("QuestionsPanel", () => {
  it("sin preguntas explica para qué sirve", () => {
    fakeServer(() => ok({}));
    renderPage(<QuestionsPanel offerId="o1" questions={[]} onChange={vi.fn(() => Promise.resolve())} />);
    expect(screen.getByText("Genera preguntas probables para preparar esta entrevista.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Generar preguntas" })).toBeDefined();
  });

  it("muestra cada pregunta con su pista desplegable", async () => {
    fakeServer(() => ok({}));
    renderPage(<QuestionsPanel offerId="o1" questions={[question]} onChange={vi.fn(() => Promise.resolve())} />);
    expect(screen.getByText("¿Cómo diseñarías una API REST?")).toBeDefined();
    const hint = screen.getByText("Habla de recursos y códigos de estado");
    expect(hint.closest("details")?.open).toBe(false);
    await userEvent.click(screen.getByText("Ver pista"));
    expect(hint.closest("details")?.open).toBe(true);
    expect(screen.getByRole("button", { name: "Volver a generar" })).toBeDefined();
  });

  it("con la IA apagada enseña el mensaje de la API y por qué", async () => {
    const calls = fakeServer(() => fail(503, "AI_UNAVAILABLE", "La generación de preguntas necesita la IA, que no está activada"));
    renderPage(<QuestionsPanel offerId="o1" questions={[]} onChange={vi.fn(() => Promise.resolve())} />);
    await userEvent.click(screen.getByRole("button", { name: "Generar preguntas" }));
    expect(calls).toContainEqual({ method: "POST", path: "/api/offers/o1/questions", body: undefined });
    expect(await screen.findByText("La generación de preguntas necesita la IA, que no está activada")).toBeDefined();
    expect(screen.getByText("Si no la has activado: la IA viene apagada para que la app no tenga coste.")).toBeDefined();
  });

  it("con éxito pide recargar la oferta, que trae las preguntas", async () => {
    fakeServer(() => ok({ questions: [question] }));
    const onChange = vi.fn(() => Promise.resolve());
    renderPage(<QuestionsPanel offerId="o1" questions={[]} onChange={onChange} />);
    await userEvent.click(screen.getByRole("button", { name: "Generar preguntas" }));
    await vi.waitFor(() => { expect(onChange).toHaveBeenCalled(); });
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
