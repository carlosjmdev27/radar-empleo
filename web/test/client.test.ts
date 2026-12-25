import { describe, expect, it, vi } from "vitest";
import { api, ApiError, request } from "../src/api/client";
import { NETWORK_ERROR_TEXT } from "../src/texts";

function stubFetch(status: number, body?: unknown) {
  const fetchMock = vi.fn(() =>
    Promise.resolve(
      new Response(body === undefined ? null : JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      }),
    ),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

async function catchError(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (error) {
    if (error instanceof ApiError) return error;
    throw error;
  }
  throw new Error("No lanzó ningún error");
}

describe("request", () => {
  it("devuelve data de una respuesta correcta", async () => {
    stubFetch(200, { success: true, data: [{ id: "1" }] });
    await expect(request("/api/offers")).resolves.toEqual([{ id: "1" }]);
  });

  it("lanza ApiError con el código, el mensaje y el estado de la API", async () => {
    stubFetch(404, { success: false, error: { code: "OFFER_NOT_FOUND", message: "La oferta no existe" } });
    const error = await catchError(request("/api/offers/x"));
    expect(error.code).toBe("OFFER_NOT_FOUND");
    expect(error.message).toBe("La oferta no existe");
    expect(error.status).toBe(404);
  });

  it("traduce un fallo de red a NETWORK_ERROR en español", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("Failed to fetch"))));
    const error = await catchError(request("/api/offers"));
    expect(error.code).toBe("NETWORK_ERROR");
    expect(error.message).toBe(NETWORK_ERROR_TEXT);
    expect(error.status).toBe(0);
  });

  it("una respuesta que no es JSON (proxy caído) no deja la pantalla en blanco", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response("Bad Gateway", { status: 502 }))));
    const error = await catchError(request("/api/offers"));
    expect(error.code).toBe("NETWORK_ERROR");
    expect(error.status).toBe(502);
  });

  it("los errores HTTP genéricos (en inglés) se muestran en español", async () => {
    stubFetch(405, { success: false, error: { code: "METHOD_NOT_ALLOWED", message: "Method Not Allowed" } });
    const error = await catchError(request("/api/offers"));
    expect(error.code).toBe("METHOD_NOT_ALLOWED");
    expect(error.message).not.toContain("Method");
    expect(error.message).toMatch(/Algo ha fallado/);
  });

  it("un error de validación muestra el detalle concreto, no solo 'Datos no válidos'", async () => {
    stubFetch(400, {
      success: false,
      error: { code: "VALIDATION_ERROR", message: "Datos no válidos", details: [{ field: "body.name", message: "No puede estar vacío" }] },
    });
    const error = await catchError(request("/api/skills"));
    expect(error.message).toBe("Datos no válidos: No puede estar vacío");
  });

  it("devuelve undefined con 204", async () => {
    stubFetch(204);
    await expect(request("/api/offers/x", { method: "DELETE" })).resolves.toBeUndefined();
  });
});

describe("api", () => {
  it("envía el cuerpo como JSON con su método y ruta", async () => {
    const fetchMock = stubFetch(201, { success: true, data: { id: "s1", name: "Python", level: 3 } });
    await api.createSkill({ name: "Python", level: 3 });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/skills",
      expect.objectContaining({ method: "POST", body: JSON.stringify({ name: "Python", level: 3 }) }),
    );
  });

  it("codifica los ids en la ruta", async () => {
    const fetchMock = stubFetch(200, { success: true, data: {} });
    await api.getOffer("a/b");
    expect(fetchMock).toHaveBeenCalledWith("/api/offers/a%2Fb", expect.anything());
  });
});
