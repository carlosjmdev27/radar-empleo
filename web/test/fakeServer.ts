import { vi } from "vitest";

export interface Call {
  method: string;
  path: string;
  body: unknown;
}

type Handler = (call: Call) => { status: number; body?: unknown };

/** Sustituye a fetch: anota cada llamada y responde con lo que diga el manejador. */
export function fakeServer(handler: Handler) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, init: RequestInit = {}) => {
      const body: unknown = typeof init.body === "string" ? JSON.parse(init.body) : undefined;
      const call = { method: init.method ?? "GET", path, body };
      calls.push(call);
      const { status, body: reply } = handler(call);
      return Promise.resolve(
        new Response(reply === undefined ? null : JSON.stringify(reply), {
          status,
          headers: { "Content-Type": "application/json" },
        }),
      );
    }),
  );
  return calls;
}

export const ok = (data: unknown, status = 200) => ({ status, body: { success: true, data } });

export const fail = (status: number, code: string, message: string) => ({
  status,
  body: { success: false, error: { code, message } },
});
