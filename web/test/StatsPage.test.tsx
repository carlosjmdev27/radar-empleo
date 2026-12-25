import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Stats } from "../src/api/types";
import { StatsPage } from "../src/pages/StatsPage";
import { fakeServer, ok } from "./fakeServer";
import { renderPage } from "./render";

const stats = (over: Partial<Stats> = {}): Stats => ({
  missing_requirements: [
    { name: "docker", offers: 3 },
    { name: "kubernetes", offers: 1 },
  ],
  applications_by_status: { saved: 2, sent: 1, interview: 1, offer_received: 0, rejected: 4 },
  ...over,
});

const EMPTY =
  "Ahora no te falta nada de lo que piden tus ofertas analizadas. Cuando analices más, verás aquí qué te conviene aprender.";

describe("StatsPage", () => {
  it("pinta lo que más falta con su número y una barra proporcional", async () => {
    fakeServer(() => ok(stats()));
    renderPage(<StatsPage />);
    const missing = await screen.findByRole("list", { name: "Lo que más te piden y no tienes" });
    const items = within(missing).getAllByRole("listitem");
    expect(items[0]?.textContent).toContain("docker · en 3 ofertas");
    expect(items[1]?.textContent).toContain("kubernetes · en 1 oferta");
    const bars = missing.querySelectorAll<HTMLElement>("[data-bar]");
    expect(bars[0]?.style.width).toBe("100%");
    expect(bars[1]?.style.width).toBe("33.3%");
  });

  it("cuenta las candidaturas con los cinco estados en español", async () => {
    fakeServer(() => ok(stats()));
    renderPage(<StatsPage />);
    const list = await screen.findByRole("list", { name: "Tus candidaturas" });
    // Cada número con su estado, en orden: así fallaría si se cruzan o salen a 0.
    expect(within(list).getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "2Guardada", "1Enviada", "1Entrevista", "0Oferta recibida", "4Descartada",
    ]);
  });

  it("sin requisitos que falten enseña el texto de ayuda", async () => {
    fakeServer(() => ok(stats({ missing_requirements: [] })));
    renderPage(<StatsPage />);
    expect(await screen.findByText(EMPTY)).toBeDefined();
    expect(screen.getByRole("list", { name: "Tus candidaturas" })).toBeDefined();
  });

  it("si falla, avisa con Reintentar", async () => {
    fakeServer(() => ({ status: 502 }));
    renderPage(<StatsPage />);
    expect(await screen.findByRole("button", { name: "Reintentar" })).toBeDefined();
  });
});
