import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, Route, Routes, useParams } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { NewOfferPage } from "../src/pages/NewOfferPage";
import { type Call, fakeServer, ok } from "./fakeServer";
import { renderPage } from "./render";

function DetailStub() {
  const { id } = useParams();
  return <p>Detalle {id}</p>;
}

function renderForm() {
  return renderPage(
    <Routes>
      <Route path="/ofertas/nueva" element={<NewOfferPage />} />
      <Route path="/ofertas/:id" element={<DetailStub />} />
      <Route path="/" element={<p>Portada</p>} />
    </Routes>,
    "/ofertas/nueva",
  );
}

const created = ok({ id: "o9", title: "Backend", company: "", url: null, description: "Python", created_at: "", updated_at: "" }, 201);
const analysis = ok({ source: "rules", requirements: [] });

function server(handler: (call: Call) => { status: number; body?: unknown } = (call) =>
  call.path.endsWith("/analysis") ? analysis : created) {
  return fakeServer(handler);
}

describe("Nueva oferta", () => {
  it("Guardar y analizar crea, analiza en ese orden y abre el detalle", async () => {
    const calls = server();
    renderForm();
    await userEvent.type(screen.getByLabelText(/^Título/), "Backend");
    await userEvent.type(screen.getByLabelText("Empresa"), "Acme");
    await userEvent.type(screen.getByLabelText("Texto de la oferta"), "Python y SQL");
    await userEvent.click(screen.getByRole("button", { name: "Guardar y analizar" }));
    expect(await screen.findByText("Detalle o9")).toBeDefined();
    expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual(["POST /api/offers", "POST /api/offers/o9/analysis"]);
    expect(calls[0]?.body).toEqual({ title: "Backend", company: "Acme", url: null, description: "Python y SQL" });
  });

  it("sin texto de la oferta no analiza", async () => {
    const calls = server();
    renderForm();
    await userEvent.type(screen.getByLabelText(/^Título/), "Backend");
    await userEvent.click(screen.getByRole("button", { name: "Guardar y analizar" }));
    expect(await screen.findByText("Detalle o9")).toBeDefined();
    expect(calls.map((c) => c.path)).toEqual(["/api/offers"]);
  });

  it("un doble clic rápido crea una sola oferta", async () => {
    let resolveCreate: (() => void) | undefined;
    const calls: Call[] = [];
    const gate = new Promise<void>((resolve) => { resolveCreate = resolve; });
    server((call) => { calls.push(call); return created; });
    // El servidor tarda: el segundo clic llega mientras el primero espera.
    const realFetch = globalThis.fetch;
    globalThis.fetch = ((...args: Parameters<typeof fetch>) => gate.then(() => realFetch(...args)));
    renderForm();
    await userEvent.type(screen.getByLabelText(/^Título/), "Backend");
    await userEvent.dblClick(screen.getByRole("button", { name: "Guardar y analizar" }));
    expect(screen.getByRole("button", { name: "Guardando…" }).hasAttribute("disabled")).toBe(true);
    resolveCreate?.();
    expect(await screen.findByText("Detalle o9")).toBeDefined();
    expect(calls.filter((c) => c.method === "POST" && c.path === "/api/offers")).toHaveLength(1);
  });

  it("un título vacío no se envía y se avisa", async () => {
    const calls = server();
    renderForm();
    await userEvent.type(screen.getByLabelText(/^Título/), "   ");
    await userEvent.click(screen.getByRole("button", { name: "Guardar y analizar" }));
    expect(screen.getByText("El título es obligatorio")).toBeDefined();
    expect(calls).toHaveLength(0);
  });

  it("un error de validación de la API aparece junto a su campo", async () => {
    server(() => ({
      status: 400,
      body: { success: false, error: { code: "VALIDATION_ERROR", message: "Datos no válidos", details: [{ field: "body.url", message: "La URL no puede llevar usuario ni contraseña" }] } },
    }));
    renderForm();
    await userEvent.type(screen.getByLabelText(/^Título/), "Backend");
    await userEvent.type(screen.getByLabelText("Enlace"), "https://user:pw@a.com");
    await userEvent.click(screen.getByRole("button", { name: "Guardar y analizar" }));
    const url = screen.getByLabelText("Enlace");
    const hint = await screen.findByText("La URL no puede llevar usuario ni contraseña");
    // Enlaza la ayuda y el error: el lector de pantalla lee los dos al llegar al campo.
    expect(url.getAttribute("aria-describedby")?.split(" ")).toContain(hint.id);
  });

  it("si el análisis falla, abre igualmente el detalle sin crear la oferta dos veces", async () => {
    const calls = server((call) =>
      call.path.endsWith("/analysis") ? { status: 500, body: { success: false, error: { code: "INTERNAL_ERROR", message: "x" } } } : created,
    );
    renderForm();
    await userEvent.type(screen.getByLabelText(/^Título/), "Backend");
    await userEvent.type(screen.getByLabelText("Texto de la oferta"), "Python");
    await userEvent.click(screen.getByRole("button", { name: "Guardar y analizar" }));
    expect(await screen.findByText("Detalle o9")).toBeDefined();
    expect(calls.filter((c) => c.path === "/api/offers")).toHaveLength(1);
  });

  it("Cancelar no está disponible mientras guarda", async () => {
    const gate = new Promise<void>(() => undefined); // el servidor no contesta nunca
    server();
    const realFetch = globalThis.fetch;
    globalThis.fetch = ((...args: Parameters<typeof fetch>) => gate.then(() => realFetch(...args)));
    renderForm();
    await userEvent.type(screen.getByLabelText(/^Título/), "Backend");
    await userEvent.click(screen.getByRole("button", { name: "Guardar y analizar" }));
    expect(screen.queryByRole("link", { name: "Cancelar" })).toBeNull();
  });

  it("si sale de la página mientras guarda, no le lleva de vuelta al detalle", async () => {
    let release: (() => void) | undefined;
    const gate = new Promise<void>((resolve) => { release = resolve; });
    server();
    const realFetch = globalThis.fetch;
    globalThis.fetch = ((...args: Parameters<typeof fetch>) => gate.then(() => realFetch(...args)));
    renderPage(
      <>
        <Link to="/">Ir a la portada</Link>
        <Routes>
          <Route path="/ofertas/nueva" element={<NewOfferPage />} />
          <Route path="/ofertas/:id" element={<DetailStub />} />
          <Route path="/" element={<p>Portada</p>} />
        </Routes>
      </>,
      "/ofertas/nueva",
    );
    await userEvent.type(screen.getByLabelText(/^Título/), "Backend");
    await userEvent.click(screen.getByRole("button", { name: "Guardar y analizar" }));
    await userEvent.click(screen.getByRole("link", { name: "Ir a la portada" }));
    release?.();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.getByText("Portada")).toBeDefined();
    expect(screen.queryByText("Detalle o9")).toBeNull();
  });

  it("avisa al llegar al máximo de caracteres en vez de recortar en silencio", async () => {
    server();
    renderForm();
    const text = screen.getByLabelText("Texto de la oferta");
    await userEvent.click(text);
    await userEvent.paste("x".repeat(20_000));
    expect(screen.getByText("Has llegado al máximo de 20.000 caracteres")).toBeDefined();
  });

  it("el aviso de título obligatorio desaparece al escribirlo, y el título se anuncia como obligatorio", async () => {
    server();
    renderForm();
    await userEvent.click(screen.getByRole("button", { name: "Guardar y analizar" }));
    const title = screen.getByLabelText(/^Título/);
    expect(document.activeElement).toBe(title);
    expect(title.hasAttribute("required")).toBe(true);
    await userEvent.type(title, "B");
    expect(screen.queryByText("El título es obligatorio")).toBeNull();
    expect(title.getAttribute("aria-invalid")).toBe("false");
  });
});
