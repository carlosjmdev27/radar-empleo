import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../src/api/client";
import { QueryState, type QueryLike } from "../src/components/QueryState";

function query<T>(overrides: Partial<QueryLike<T>>): QueryLike<T> {
  return { isPending: false, isError: false, error: null, data: undefined, refetch: vi.fn(), ...overrides };
}

describe("QueryState", () => {
  it("muestra Cargando… mientras espera", () => {
    render(<QueryState query={query({ isPending: true })}>{() => <p>datos</p>}</QueryState>);
    expect(screen.getByText("Cargando…")).toBeDefined();
  });

  it("muestra el error y Reintentar llama a refetch", async () => {
    const refetch = vi.fn();
    const error = new ApiError("NETWORK_ERROR", "Sin conexión", 0);
    render(
      <QueryState query={query({ isError: true, error, refetch })}>{() => <p>datos</p>}</QueryState>,
    );
    expect(screen.getByText("Sin conexión")).toBeDefined();
    await userEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(refetch).toHaveBeenCalledOnce();
  });

  it("un error que no es de la API muestra un texto genérico en español", () => {
    render(
      <QueryState query={query({ isError: true, error: new Error("boom") })}>{() => <p>datos</p>}</QueryState>,
    );
    expect(screen.queryByText("boom")).toBeNull();
    expect(screen.getByText(/Algo ha fallado/)).toBeDefined();
  });

  it("si falla una recarga con datos ya cargados, los mantiene y avisa encima", async () => {
    const refetch = vi.fn();
    const error = new ApiError("NETWORK_ERROR", "Sin conexión", 0);
    render(
      <QueryState query={query({ isError: true, error, data: ["a"], refetch })}>
        {(items) => <p>{items.length} datos</p>}
      </QueryState>,
    );
    expect(screen.getByText("1 datos")).toBeDefined();
    expect(screen.getByText("Sin conexión")).toBeDefined();
    await userEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(refetch).toHaveBeenCalledOnce();
  });

  it("muestra el texto vacío si no hay datos", () => {
    render(
      <QueryState query={query({ data: [] })} empty="Aún no hay ofertas">
        {() => <p>datos</p>}
      </QueryState>,
    );
    expect(screen.getByText("Aún no hay ofertas")).toBeDefined();
  });

  it("pinta los datos cuando los hay", () => {
    render(<QueryState query={query({ data: ["a"] })}>{(items) => <p>{items.length} datos</p>}</QueryState>);
    expect(screen.getByText("1 datos")).toBeDefined();
  });
});
