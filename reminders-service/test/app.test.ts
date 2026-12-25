import request from "supertest";
import { describe, expect, it } from "vitest";

import { createApp } from "../src/app.js";
import { ConfigError, loadConfig } from "../src/config.js";
import { openDatabase } from "../src/db.js";
import { TEST_KEY, testConfig } from "./helpers.js";

interface ErrorBody {
  success: false;
  error: { code: string; message: string };
}

function app() {
  return createApp({ db: openDatabase(":memory:"), config: testConfig() });
}

describe("app skeleton", () => {
  it("health ok", async () => {
    const r = await request(app()).get("/api/health");
    expect(r.status).toBe(200);
    expect(r.body).toEqual({ success: true, data: { status: "ok" } });
  });

  it("an unexpected error is a 500 without trace or internal message", async () => {
    const db = openDatabase(":memory:");
    const server = createApp({ db, config: testConfig() });
    db.close(); // cualquier consulta fallará con un error de better-sqlite3
    const r = await request(server).get("/api/reminders");
    expect(r.status).toBe(500);
    expect(r.body).toEqual({ success: false, error: { code: "INTERNAL_ERROR", message: expect.any(String) as string } });
    expect(r.text).not.toMatch(/database|better-sqlite3|\.ts:|at /i);
  });

  it.each(["127.0.0.1:8001", "localhost", "[::1]:8001", "reminders-service:8001"])("accepts local host %s", async (host) => {
    const r = await request(app()).get("/api/health").set("Host", host);
    expect(r.status).toBe(200);
  });

  it.each(["evil.example.com", "10.0.0.5:8001", "134744072", "0x08080808:8001"])("rejects non-local host %s (DNS rebinding)", async (host) => {
    const r = await request(app()).get("/api/health").set("Host", host);
    expect(r.status).toBe(400);
    expect((r.body as ErrorBody).error.code).toBe("INVALID_HOST");
    expect(r.headers["x-content-type-options"]).toBe("nosniff");
  });

  it("unknown route uses envelope", async () => {
    const r = await request(app()).get("/api/nope");
    expect(r.status).toBe(404);
    expect(r.body).toMatchObject({ success: false, error: { code: "NOT_FOUND" } });
  });

  it("security headers from helmet", async () => {
    const r = await request(app()).get("/api/health");
    expect(r.headers["x-content-type-options"]).toBe("nosniff");
    expect(r.headers["x-powered-by"]).toBeUndefined();
  });

  it("body over 10kb is 413", async () => {
    const r = await request(app())
      .put("/api/health")
      .set("content-type", "application/json")
      .send(JSON.stringify({ x: "a".repeat(11 * 1024) }));
    expect(r.status).toBe(413);
    expect((r.body as ErrorBody).error.code).toBe("PAYLOAD_TOO_LARGE");
  });

  it("unsupported content encoding is 415, not 500", async () => {
    const r = await request(app())
      .put("/api/health")
      .set("content-type", "application/json")
      .set("content-encoding", "foo")
      .send("{}");
    expect(r.status).toBe(415);
    expect((r.body as ErrorBody).error.code).toBe("UNSUPPORTED_MEDIA_TYPE");
  });

  it("malformed json is 400", async () => {
    const r = await request(app())
      .put("/api/health")
      .set("content-type", "application/json")
      .send("{not json");
    expect(r.status).toBe(400);
    expect((r.body as ErrorBody).error.code).toBe("VALIDATION_ERROR");
  });
});

describe("loadConfig", () => {
  it.each([
    ["missing", {}],
    ["short", { INTERNAL_API_KEY: "short" }],
    ["example", { INTERNAL_API_KEY: "cambia-esta-clave-por-una-larga-y-aleatoria" }],
  ])("rejects %s key", (_name, env) => {
    expect(() => loadConfig(env)).toThrow(ConfigError);
  });

  it.each([
    ["REMINDERS_PORT", { REMINDERS_PORT: "abc" }],
    ["REMINDERS_PORT", { REMINDERS_PORT: "70000" }],
    ["REMINDERS_DB_PATH", { REMINDERS_DB_PATH: "  " }],
  ])("explains an invalid %s in Spanish", (variable, extra) => {
    let message = "";
    try {
      loadConfig({ INTERNAL_API_KEY: TEST_KEY, ...extra });
    } catch (error) {
      message = error instanceof Error ? error.message : "";
    }
    expect(message).toContain(variable);
    expect(message).not.toMatch(/Invalid|expected/);
  });

  it("trims the key like offers-service does", () => {
    expect(loadConfig({ INTERNAL_API_KEY: `  ${TEST_KEY}  ` }).internalApiKey).toBe(TEST_KEY);
  });

  it.each([
    ["non-ASCII", "clave-con-eñe-0123456789-abcdefghijk"],
    ["inner newline", "clave-con\nsalto-0123456789-abcdefghijk"],
  ])("rejects a %s key like offers-service does", (_name, key) => {
    expect(() => loadConfig({ INTERNAL_API_KEY: key })).toThrow(ConfigError);
  });

  it("defaults port and db path", () => {
    const config = loadConfig({ INTERNAL_API_KEY: TEST_KEY });
    expect(config).toEqual({
      port: 8001,
      host: "127.0.0.1",
      dbPath: "data/reminders.sqlite",
      internalApiKey: TEST_KEY,
    });
  });

  it("accepts REMINDERS_HOST=0.0.0.0 for Docker (port not published)", () => {
    expect(loadConfig({ INTERNAL_API_KEY: TEST_KEY, REMINDERS_HOST: " 0.0.0.0 " }).host).toBe("0.0.0.0");
  });

  it("rejects any other REMINDERS_HOST", () => {
    for (const host of ["192.168.1.10", "example.com", ""]) {
      expect(() => loadConfig({ INTERNAL_API_KEY: TEST_KEY, REMINDERS_HOST: host })).toThrow(
        /REMINDERS_HOST debe ser 127\.0\.0\.1 o 0\.0\.0\.0/,
      );
    }
  });

  it("does not leak the key in the error message", () => {
    let message = "";
    try {
      loadConfig({ INTERNAL_API_KEY: "short-secret" });
    } catch (error) {
      message = error instanceof Error ? error.message : "";
    }
    expect(message).toContain("INTERNAL_API_KEY");
    expect(message).not.toContain("short-secret");
  });
});
