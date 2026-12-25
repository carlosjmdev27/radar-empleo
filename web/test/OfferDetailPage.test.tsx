import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import type { OfferDetail } from "../src/api/types";
import { OfferDetailPage } from "../src/pages/OfferDetailPage";
import { type Call, fail, fakeServer, ok } from "./fakeServer";
import { renderPage } from "./render";

function detail(overrides: Partial<OfferDetail> = {}): OfferDetail {
  return {
    id: "o1",
    title: "Backend Python",
    company: "Acme",
    url: "https://acme.example/empleo",
    description: "Buscamos Python y SQL.",
    created_at: "2026-12-20T10:00:00Z",
    updated_at: "2026-12-20T10:00:00Z",
    application: { status: "saved", interview_at: null, reminder_sync: "none", history: [{ status: "saved", changed_at: "2026-12-20T10:00:00Z" }] },
    requirements: [
      { id: "r1", name: "python", kind: "required", source: "rules" },
      { id: "r2", name: "docker", kind: "desirable", source: "rules" },
    ],
    fit: { score: 67, items: [{ name: "python", kind: "required", status: "met" }, { name: "docker", kind: "desirable", status: "missing" }] },
    questions: [],
    ...overrides,
  };
}

type Handler = (call: Call) => { status: number; body?: unknown } | undefined;

function server(offer: OfferDetail, extra: Handler = () => undefined) {
  return fakeServer((call) => extra(call) ?? (call.method === "GET" ? ok(offer) : ok({})));
}

function renderDetail() {
  return renderPage(
    <Routes>
      <Route path="/ofertas/:id" element={<OfferDetailPage />} />
      <Route path="/" element={<p>Portada</p>} />
    </Routes>,
    "/ofertas/o1",
  );
}

describe("Detalle de la oferta", () => {
  it("pinta la nota, la frase de puntos, los chips y la leyenda", async () => {
    server(detail());
    renderDetail();
    expect(await screen.findByText("67 %")).toBeDefined();
    expect(screen.getByText("Cumples 2 de 3 puntos")).toBeDefined();
    const required = screen.getByRole("list", { name: "Obligatorio" });
    expect(within(required).getByText(/python/).textContent).toContain("✓");
    expect(within(screen.getByRole("list", { name: "Deseable" })).getByText(/docker/).textContent).toContain("✗");
    expect(screen.getByText("✓ Lo tienes · ~ A medias · ✗ Te falta")).toBeDefined();
  });

  it("sin requisitos invita a analizar", async () => {
    server(detail({ requirements: [], fit: { score: null, items: [] } }));
    renderDetail();
    expect(await screen.findByText("Analiza la oferta para ver qué pide.")).toBeDefined();
  });

  it("el texto hostil se ve literal y un título de 200 caracteres se muestra entero", async () => {
    const title = "T".repeat(200);
    server(detail({ title, description: "<script>alert(1)</script>\nSegunda línea" }));
    const { container } = renderDetail();
    expect(await screen.findByRole("heading", { name: title })).toBeDefined();
    expect(screen.getByText(/<script>alert\(1\)<\/script>/)).toBeDefined();
    expect(container.querySelector("script")).toBeNull();
  });

  it("el enlace abre en otra pestaña sin pasar la página de origen", async () => {
    server(detail());
    renderDetail();
    const link = await screen.findByRole("link", { name: /Ver la oferta original/ });
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toContain("noreferrer");
  });

  it("solo ofrece los cambios de estado permitidos", async () => {
    server(detail({ application: { ...detail().application, status: "sent" } }));
    renderDetail();
    expect(await screen.findByRole("button", { name: "Tengo entrevista" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Descartar" })).toBeDefined();
    expect(screen.queryByRole("button", { name: "Marcar como enviada" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Me han hecho una oferta" })).toBeNull();
  });

  it("Tengo entrevista pide fecha y la envía con su desfase", async () => {
    const calls = server(detail({ application: { ...detail().application, status: "sent" } }));
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Tengo entrevista" }));
    await userEvent.type(screen.getByLabelText("Fecha y hora de la entrevista"), "2027-01-14T10:00");
    await userEvent.click(screen.getByRole("button", { name: "Guardar entrevista" }));
    const put = calls.find((c) => c.method === "PUT");
    expect(put?.path).toBe("/api/offers/o1/application");
    const body = put?.body as { status: string; interview_at: string };
    expect(body.status).toBe("interview");
    expect(new Date(body.interview_at).getTime()).toBe(new Date("2027-01-14T10:00").getTime());
  });

  it("una fecha pasada muestra el mensaje de la API junto al campo", async () => {
    server(detail({ application: { ...detail().application, status: "sent" } }), (call) =>
      call.method === "PUT" ? fail(422, "INTERVIEW_DATE_IN_PAST", "La fecha de la entrevista debe ser futura") : undefined,
    );
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Tengo entrevista" }));
    const field = screen.getByLabelText("Fecha y hora de la entrevista");
    await userEvent.type(field, "2020-01-14T10:00");
    await userEvent.click(screen.getByRole("button", { name: "Guardar entrevista" }));
    const message = await screen.findByText("La fecha de la entrevista debe ser futura");
    expect(field.getAttribute("aria-describedby")).toBe(message.id);
  });

  it("con recordatorios pendientes avisa y Reintentar llama a la sincronización", async () => {
    const calls = server(detail({ application: { ...detail().application, status: "sent", reminder_sync: "pending" } }));
    renderDetail();
    expect(await screen.findByText("Los recordatorios no están al día (el servicio no respondía).")).toBeDefined();
    await userEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(calls).toContainEqual({ method: "POST", path: "/api/reminder-sync", body: undefined });
  });

  it("borrar pide confirmación; con el servicio caído explica el 503 y sigue en la página", async () => {
    const calls = server(detail(), (call) =>
      call.method === "DELETE"
        ? fail(503, "REMINDERS_UNAVAILABLE", "El servicio de recordatorios no responde; inténtalo en un momento")
        : undefined,
    );
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Borrar oferta" }));
    expect(calls.some((c) => c.method === "DELETE")).toBe(false);
    await userEvent.click(screen.getByRole("button", { name: "Sí, borrar" }));
    expect(await screen.findByText("El servicio de recordatorios no responde; inténtalo en un momento")).toBeDefined();
    expect(screen.queryByText("Portada")).toBeNull();
  });

  it("borrar con éxito vuelve a la portada", async () => {
    server(detail(), (call) => (call.method === "DELETE" ? { status: 204 } : undefined));
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Borrar oferta" }));
    await userEvent.click(screen.getByRole("button", { name: "Sí, borrar" }));
    expect(await screen.findByText("Portada")).toBeDefined();
  });

  it("Analizar de nuevo dice con qué se analizó", async () => {
    const calls = server(detail(), (call) =>
      call.path.endsWith("/analysis") ? ok({ source: "rules", requirements: [] }) : undefined,
    );
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Analizar de nuevo" }));
    expect(await screen.findByText("Analizado con reglas")).toBeDefined();
    expect(calls).toContainEqual({ method: "POST", path: "/api/offers/o1/analysis", body: undefined });
  });

  it("añadir y quitar requisitos a mano", async () => {
    const calls = server(detail());
    renderDetail();
    await userEvent.type(await screen.findByLabelText("Requisito"), "Kubernetes");
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "Deseable");
    await userEvent.click(screen.getByRole("button", { name: "Añadir requisito" }));
    expect(calls).toContainEqual({ method: "POST", path: "/api/offers/o1/requirements", body: { name: "Kubernetes", kind: "desirable" } });
    await userEvent.click(screen.getByRole("button", { name: "Quitar requisito python" }));
    expect(calls).toContainEqual({ method: "DELETE", path: "/api/offers/o1/requirements/r1", body: undefined });
  });

  it("Editar guarda los cambios con PATCH", async () => {
    const calls = server(detail());
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Editar" }));
    const title = screen.getByLabelText(/^Título/);
    await userEvent.clear(title);
    await userEvent.type(title, "Backend Senior");
    await userEvent.click(screen.getByRole("button", { name: "Guardar cambios" }));
    const patch = calls.find((c) => c.method === "PATCH");
    expect(patch?.path).toBe("/api/offers/o1");
    expect((patch?.body as { title: string }).title).toBe("Backend Senior");
  });

  it("una oferta que no existe lo dice y ofrece volver", async () => {
    fakeServer(() => fail(404, "OFFER_NOT_FOUND", "La oferta no existe"));
    renderDetail();
    expect(await screen.findByText("La oferta no existe")).toBeDefined();
    expect(screen.getByRole("link", { name: "Volver a las ofertas" })).toBeDefined();
  });

  it("borrar con éxito quita el detalle de la caché y recarga la lista", async () => {
    server(detail(), (call) => (call.method === "DELETE" ? { status: 204 } : undefined));
    const { client } = renderDetail();
    client.setQueryData(["offers"], []);
    client.setQueryData(["stats"], {});
    await userEvent.click(await screen.findByRole("button", { name: "Borrar oferta" }));
    await userEvent.click(screen.getByRole("button", { name: "Sí, borrar" }));
    expect(await screen.findByText("Portada")).toBeDefined();
    expect(client.getQueryData(["offer", "o1"])).toBeUndefined();
    expect(client.getQueryState(["offers"])?.isInvalidated).toBe(true);
    expect(client.getQueryState(["stats"])?.isInvalidated).toBe(true);
  });

  it("si el reintento sigue sin conseguirlo, lo dice", async () => {
    server(detail({ application: { ...detail().application, status: "sent", reminder_sync: "pending" } }), (call) =>
      call.path === "/api/reminder-sync" ? ok({ synced: 0, failed: 1 }) : undefined,
    );
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Reintentar" }));
    expect(await screen.findByText("El servicio de recordatorios sigue sin responder. Prueba de nuevo en un momento.")).toBeDefined();
  });

  it("si el reintento falla por red, enseña el error", async () => {
    server(detail({ application: { ...detail().application, status: "sent", reminder_sync: "pending" } }), (call) =>
      call.path === "/api/reminder-sync" ? fail(500, "INTERNAL_ERROR", "Error interno del servidor") : undefined,
    );
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Reintentar" }));
    expect(await screen.findByText("Error interno del servidor")).toBeDefined();
  });

  it("Descartar pide confirmación porque no se puede deshacer", async () => {
    const calls = server(detail({ application: { ...detail().application, status: "sent" } }));
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Tengo entrevista" }));
    await userEvent.click(screen.getByRole("button", { name: "Descartar" }));
    expect(calls.some((c) => c.method === "PUT")).toBe(false);
    expect(screen.queryByLabelText("Fecha y hora de la entrevista")).toBeNull(); // se cierra el de la fecha
    const confirm = screen.getByRole("button", { name: "Sí, descartar" });
    expect(document.activeElement).toBe(confirm);
    await userEvent.click(confirm);
    expect(calls).toContainEqual({ method: "PUT", path: "/api/offers/o1/application", body: { status: "rejected" } });
  });

  it("un error viejo de requisitos desaparece al hacer otra operación con éxito", async () => {
    server(detail(), (call) =>
      call.method === "POST" && call.path.endsWith("/requirements") ? fail(422, "X", "Ya está en la oferta") : undefined,
    );
    renderDetail();
    await userEvent.type(await screen.findByLabelText("Requisito"), "python");
    await userEvent.click(screen.getByRole("button", { name: "Añadir requisito" }));
    expect(await screen.findByText("Ya está en la oferta")).toBeDefined();
    await userEvent.click(screen.getByRole("button", { name: "Quitar requisito docker" }));
    await waitFor(() => { expect(screen.queryByText("Ya está en la oferta")).toBeNull(); });
  });

  it("el campo de fecha no deja teclear años de más de 4 cifras y recibe el foco", async () => {
    server(detail({ application: { ...detail().application, status: "sent" } }));
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Tengo entrevista" }));
    const field = screen.getByLabelText("Fecha y hora de la entrevista");
    expect(field.getAttribute("max")).toBe("9999-12-31T23:59");
    expect(document.activeElement).toBe(field);
  });

  it("al editar con el título vacío, avisa y lo enfoca", async () => {
    const calls = server(detail());
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Editar" }));
    const title = screen.getByLabelText(/^Título/);
    expect(document.activeElement).toBe(title);
    await userEvent.clear(title);
    await userEvent.click(screen.getByRole("button", { name: "Guardar cambios" }));
    expect(screen.getByText("El título es obligatorio")).toBeDefined();
    expect(document.activeElement).toBe(title);
    expect(calls.some((c) => c.method === "PATCH")).toBe(false);
  });

  it("enseña las preguntas de entrevista de la oferta", async () => {
    server(detail({ questions: [{ id: "q1", question: "¿Qué es un índice?", hint: null }] }));
    renderDetail();
    expect(await screen.findByRole("heading", { name: "Preguntas de entrevista" })).toBeDefined();
    expect(screen.getByText("¿Qué es un índice?")).toBeDefined();
  });

  it("al generar preguntas, aparecen en el detalle", async () => {
    let generated = false;
    const withQuestion = detail({ questions: [{ id: "q1", question: "¿Qué es un índice?", hint: null }] });
    fakeServer((call) => {
      if (call.method === "POST" && call.path.endsWith("/questions")) { generated = true; return ok({ questions: withQuestion.questions }); }
      return ok(generated ? withQuestion : detail());
    });
    renderDetail();
    await userEvent.click(await screen.findByRole("button", { name: "Generar preguntas" }));
    expect(await screen.findByText("¿Qué es un índice?")).toBeDefined();
  });

  it("un cambio en la candidatura marca como caducadas las estadísticas", async () => {
    server(detail());
    const { client } = renderDetail();
    client.setQueryData(["stats"], {});
    await userEvent.click(await screen.findByRole("button", { name: "Marcar como enviada" }));
    await waitFor(() => { expect(client.getQueryState(["stats"])?.isInvalidated).toBe(true); });
  });
});
