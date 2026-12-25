import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { OfferSummary } from "../src/api/types";
import { FitBadge } from "../src/components/FitBadge";
import { OffersPage } from "../src/pages/OffersPage";
import { NETWORK_ERROR_TEXT } from "../src/texts";
import { fakeServer, ok } from "./fakeServer";
import { renderPage } from "./render";

const OFFERS: OfferSummary[] = [
  { id: "o1", title: "Backend Python", company: "Acme", status: "sent", created_at: "2026-12-20T10:00:00Z", fit_score: 67 },
  { id: "o2", title: "Frontend React", company: "", status: "saved", created_at: "2026-12-21T10:00:00Z", fit_score: null },
];

describe("Lista de ofertas", () => {
  it("vacía explica qué hacer y ofrece crear una", async () => {
    fakeServer(() => ok([]));
    renderPage(<OffersPage />);
    expect(await screen.findByText("Aún no tienes ofertas. Pega la primera y verás cuánto encajas.")).toBeDefined();
    expect(screen.getByRole("link", { name: "+ Nueva oferta" }).getAttribute("href")).toBe("/ofertas/nueva");
  });

  it("muestra nombre, encaje y estado en español, con enlace al detalle", async () => {
    fakeServer(() => ok(OFFERS));
    renderPage(<OffersPage />);
    const row = (await screen.findByRole("link", { name: "Backend Python" })).closest("tr");
    expect(row).not.toBeNull();
    const cells = within(row as HTMLElement);
    expect(cells.getByText("Acme")).toBeDefined();
    expect(cells.getByText("67 %")).toBeDefined();
    expect(cells.getByText("Enviada")).toBeDefined();
    expect(screen.getByRole("link", { name: "Backend Python" }).getAttribute("href")).toBe("/ofertas/o1");
    expect(screen.getByText("Sin analizar")).toBeDefined();
    expect(screen.queryByText("sent")).toBeNull();
  });

  it("con la API caída muestra el mensaje de red y Reintentar vuelve a pedir", async () => {
    const fetchMock = vi.fn(() => Promise.reject(new TypeError("Failed to fetch")));
    vi.stubGlobal("fetch", fetchMock);
    renderPage(<OffersPage />);
    expect(await screen.findByText(NETWORK_ERROR_TEXT)).toBeDefined();
    await userEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});

describe("FitBadge", () => {
  it.each([
    [85, "85 %", "green"],
    [70, "70 %", "green"],
    [69, "69 %", "amber"],
    [40, "40 %", "amber"],
    [39, "39 %", "red"],
  ])("%i → %s en %s", (score, text, color) => {
    renderPage(<FitBadge score={score} />);
    expect(screen.getByText(text).className).toContain(color);
  });

  it("sin nota dice Sin analizar", () => {
    renderPage(<FitBadge score={null} />);
    expect(screen.getByText("Sin analizar")).toBeDefined();
  });
});
