import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import type { Reminder } from "../src/api/types";
import { Layout } from "../src/components/Layout";
import { RemindersPage } from "../src/pages/RemindersPage";
import { fail, fakeServer, ok } from "./fakeServer";
import { renderPage } from "./render";

const reminder = (over: Partial<Reminder> = {}): Reminder => ({
  id: "r1",
  application_id: "a1",
  type: "follow_up",
  title: "Preguntar por la candidatura: Backend en Acme",
  due_at: "2099-01-10T09:00:00+00:00",
  done: false,
  ...over,
});

const overdue = reminder({ id: "r0", title: "Entrevista: Data en Beta", type: "interview", due_at: "2020-01-01T09:00:00+00:00" });

function renderWithMenu() {
  return renderPage(
    <Routes>
      <Route element={<Layout />}>
        <Route path="/recordatorios" element={<RemindersPage />} />
      </Route>
    </Routes>,
    "/recordatorios",
  );
}

describe("RemindersPage", () => {
  it("lista los pendientes con su fecha y marca los vencidos", async () => {
    fakeServer(() => ok([overdue, reminder()]));
    renderPage(<RemindersPage />);
    const items = await screen.findAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(within(items[0] as HTMLElement).getByText("Vencido")).toBeDefined();
    expect(within(items[1] as HTMLElement).queryByText("Vencido")).toBeNull();
    expect(within(items[1] as HTMLElement).getByText(/vence el/)).toBeDefined();
  });

  it("Hecho lo envía y lo quita de la lista", async () => {
    let done = false;
    const calls = fakeServer((call) => {
      if (call.method === "PATCH") { done = true; return ok({ ...reminder(), done: true }); }
      return ok(done ? [overdue] : [overdue, reminder()]);
    });
    renderPage(<RemindersPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Hecho: Preguntar por la candidatura: Backend en Acme" }));
    expect(calls).toContainEqual({ method: "PATCH", path: "/api/reminders/r1", body: { done: true } });
    await waitFor(() => { expect(screen.getAllByRole("listitem")).toHaveLength(1); });
    expect(screen.queryByText("Preguntar por la candidatura: Backend en Acme")).toBeNull();
    // El foco no se pierde al desaparecer el botón: va al título y se anuncia el cambio.
    expect(document.activeElement).toBe(screen.getByRole("heading", { name: "Recordatorios" }));
    expect(screen.getByRole("status").textContent).toBe("Recordatorio marcado como hecho.");
  });

  it("al marcar uno, el contador del menú baja", async () => {
    let done = false;
    fakeServer((call) => {
      if (call.method === "PATCH") { done = true; return ok({ ...reminder(), done: true }); }
      return ok(done ? [overdue] : [overdue, reminder()]);
    });
    renderWithMenu();
    await userEvent.click(await screen.findByRole("button", { name: /^Hecho: Preguntar/ }));
    expect(await screen.findByRole("link", { name: "Recordatorios (1)" })).toBeDefined();
  });

  it("si el recordatorio ya no existe, vuelve a pedir la lista", async () => {
    let gone = false;
    fakeServer((call) => {
      if (call.method === "PATCH") { gone = true; return fail(404, "REMINDER_NOT_FOUND", "Recordatorio no encontrado"); }
      return ok(gone ? [] : [reminder()]);
    });
    renderPage(<RemindersPage />);
    await userEvent.click(await screen.findByRole("button", { name: /^Hecho/ }));
    expect(await screen.findByText(/No tienes recordatorios pendientes/)).toBeDefined();
  });

  it("si marcar falla, lo dice junto al recordatorio y no lo quita", async () => {
    fakeServer((call) => (call.method === "PATCH" ? fail(500, "INTERNAL_ERROR", "Error interno del servidor") : ok([reminder()])));
    renderPage(<RemindersPage />);
    await userEvent.click(await screen.findByRole("button", { name: /^Hecho/ }));
    expect(await screen.findByText("Error interno del servidor")).toBeDefined();
    expect(screen.getByText("Preguntar por la candidatura: Backend en Acme")).toBeDefined();
  });

  it("sin pendientes enseña cómo se crean", async () => {
    fakeServer(() => ok([]));
    renderPage(<RemindersPage />);
    expect(
      await screen.findByText("No tienes recordatorios pendientes. Se crean solos al enviar una candidatura o tener una entrevista."),
    ).toBeDefined();
  });

  it("si el servicio no responde, avisa con Reintentar", async () => {
    fakeServer(() => ({ status: 502 }));
    renderPage(<RemindersPage />);
    expect(await screen.findByRole("button", { name: "Reintentar" })).toBeDefined();
  });

  it("el menú muestra cuántos hay pendientes", async () => {
    fakeServer(() => ok([overdue, reminder()]));
    renderWithMenu();
    expect(await screen.findByRole("link", { name: "Recordatorios (2)" })).toBeDefined();
  });

  it("si la consulta falla, el menú sale sin número", async () => {
    fakeServer(() => ({ status: 502 }));
    renderWithMenu();
    await screen.findByRole("button", { name: "Reintentar" });
    expect(screen.getByRole("link", { name: "Recordatorios" })).toBeDefined();
  });

  it("si falla una recarga, el menú quita el número viejo", async () => {
    let down = false;
    fakeServer(() => (down ? { status: 502 } : ok([overdue, reminder()])));
    const { client } = renderWithMenu();
    await screen.findByRole("link", { name: "Recordatorios (2)" });
    down = true;
    await client.refetchQueries({ queryKey: ["reminders"] });
    expect(await screen.findByRole("link", { name: "Recordatorios" })).toBeDefined();
  });
});
