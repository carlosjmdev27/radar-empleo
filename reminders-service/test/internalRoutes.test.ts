import request from "supertest";
import { beforeEach, describe, expect, it } from "vitest";

import { createApp } from "../src/app.js";
import { openDatabase } from "../src/db.js";
import { TEST_KEY, testConfig } from "./helpers.js";

const APP_A = "11111111-1111-4111-8111-111111111111";
const BASE = `/internal/applications/${APP_A}/reminders`;

interface Body {
  success: boolean;
  data?: { id: string; title: string; due_at: string; done: boolean; deleted?: number };
  error?: { code: string; message: string; details?: { field: string }[] };
}

let app: ReturnType<typeof createApp>;

beforeEach(() => {
  app = createApp({ db: openDatabase(":memory:"), config: testConfig() });
});

/** key = null: la petición va sin cabecera X-Internal-Key. */
function put(type: string, payload: object, key: string | null = TEST_KEY, appId = APP_A) {
  const req = request(app).put(`/internal/applications/${appId}/reminders/${type}`);
  return (key === null ? req : req.set("X-Internal-Key", key)).send(payload);
}

const valid = { title: "Entrevista mañana: Backend · Acme", due_at: "2027-01-10T09:00:00+01:00" };

describe("PUT /internal/applications/:applicationId/reminders/:type", () => {
  it("PUT twice is idempotent", async () => {
    const first = await put("interview", valid);
    const second = await put("interview", { ...valid, title: "Nuevo título" });
    expect(first.status).toBe(200);
    expect(second.status).toBe(200);
    expect((second.body as Body).data?.id).toBe((first.body as Body).data?.id);
    expect((second.body as Body).data?.title).toBe("Nuevo título");
    expect((first.body as Body).data?.due_at).toBe("2027-01-10T08:00:00.000Z");
    const list = await request(app).get("/api/reminders");
    expect((list.body as { data: unknown[] }).data).toHaveLength(1);
  });

  it("PUT with the same due date keeps done (e.g. the offer was renamed)", async () => {
    const id = ((await put("follow_up", valid)).body as Body).data?.id ?? "";
    const patched = await request(app).patch(`/api/reminders/${id}`).send({ done: true });
    expect((patched.body as Body).data?.done).toBe(true);
    const renamed = await put("follow_up", { ...valid, title: "Otro título" });
    expect((renamed.body as Body).data).toMatchObject({ title: "Otro título", done: true });
  });

  it("PUT with a new due date reopens it", async () => {
    const id = ((await put("interview", valid)).body as Body).data?.id ?? "";
    await request(app).patch(`/api/reminders/${id}`).send({ done: true });
    const moved = await put("interview", { ...valid, due_at: "2027-01-20T09:00:00+01:00" });
    expect((moved.body as Body).data?.done).toBe(false);
  });

  it("treats an uppercase application id as the same application", async () => {
    await put("interview", valid);
    const upper = await put("interview", valid, TEST_KEY, APP_A.toUpperCase());
    expect(upper.status).toBe(200);
    const list = await request(app).get("/api/reminders");
    expect((list.body as { data: unknown[] }).data).toHaveLength(1);
  });

  it.each([
    ["due_at without offset", { ...valid, due_at: "2027-01-10T09:00:00" }],
    ["an impossible date", { ...valid, due_at: "2027-02-30T09:00:00Z" }],
    ["an empty title", { ...valid, title: "   " }],
    ["a title over 200 chars", { ...valid, title: "x".repeat(201) }],
    ["an extra field", { ...valid, done: true }],
    // En UTC pasaría al año 10000: toISOString() daría "+010000-..." y rompería el orden.
    ["a date past year 9999 in UTC", { ...valid, due_at: "9999-12-31T23:00:00-05:00" }],
    ["a date before year 1 in UTC", { ...valid, due_at: "0000-01-01T00:00:00+01:00" }],
  ])("rejects %s with 400", async (_name, payload) => {
    const r = await put("interview", payload);
    expect(r.status).toBe(400);
    expect((r.body as Body).error?.code).toBe("VALIDATION_ERROR");
  });

  it("an invalid date gives a single, clear error", async () => {
    const r = await put("interview", { ...valid, due_at: "abc" });
    const details = (r.body as { error: { details: unknown[] } }).error.details;
    expect(details).toHaveLength(1);
  });

  it("unknown type is 400", async () => {
    const r = await put("party", valid);
    expect(r.status).toBe(400);
    expect((r.body as Body).error?.details?.[0]?.field).toBe("type");
  });

  it("application id that is not a UUID is 400", async () => {
    const r = await put("interview", valid, TEST_KEY, "not-a-uuid");
    expect(r.status).toBe(400);
  });
});

describe("DELETE /internal/applications/:applicationId/reminders", () => {
  it("DELETE removes both types and is idempotent", async () => {
    await put("interview", valid);
    await put("follow_up", valid);
    await put("interview", valid, TEST_KEY, "22222222-2222-4222-8222-222222222222");
    const first = await request(app).delete(BASE).set("X-Internal-Key", TEST_KEY);
    expect(first.status).toBe(200);
    expect(first.body).toEqual({ success: true, data: { deleted: 2 } });
    const second = await request(app).delete(BASE).set("X-Internal-Key", TEST_KEY);
    expect(second.body).toEqual({ success: true, data: { deleted: 0 } });
    const list = await request(app).get("/api/reminders");
    expect((list.body as { data: unknown[] }).data).toHaveLength(1);
  });
});

describe("DELETE /internal/applications/:applicationId/reminders/:type", () => {
  it("removes only that type and is idempotent", async () => {
    await put("interview", valid);
    await put("follow_up", valid);
    const first = await request(app).delete(`${BASE}/follow_up`).set("X-Internal-Key", TEST_KEY);
    expect(first.body).toEqual({ success: true, data: { deleted: 1 } });
    const second = await request(app).delete(`${BASE}/follow_up`).set("X-Internal-Key", TEST_KEY);
    expect(second.body).toEqual({ success: true, data: { deleted: 0 } });
    const list = await request(app).get("/api/reminders");
    expect((list.body as { data: { type: string }[] }).data.map((r) => r.type)).toEqual(["interview"]);
  });

  it("needs the key and a valid type", async () => {
    expect((await request(app).delete(`${BASE}/follow_up`)).status).toBe(401);
    const bad = await request(app).delete(`${BASE}/other`).set("X-Internal-Key", TEST_KEY);
    expect(bad.status).toBe(400);
  });
});

describe("malformed URLs", () => {
  it("a badly encoded id is 400, not 500", async () => {
    const r = await request(app).patch("/api/reminders/%ZZ").send({ done: true });
    expect(r.status).toBe(400);
    expect((r.body as Body).error?.code).toBe("VALIDATION_ERROR");
  });
});

describe("internal key", () => {
  const unauthorized = { success: false, error: { code: "UNAUTHORIZED", message: "No autorizado" } };

  it.each([null, "", "wrong", "x".repeat(200), TEST_KEY.slice(0, -1)])("bad key %s is 401", async (key) => {
    const r = await put("interview", valid, key);
    expect(r.status).toBe(401);
    expect(r.body).toEqual(unauthorized);
  });

  it("checks the key before validating the body", async () => {
    const r = await put("party", {}, "wrong");
    expect(r.status).toBe(401);
  });

  it.each([
    ["malformed JSON", "{not json"],
    ["a body over 10 KB", JSON.stringify({ title: "x".repeat(11 * 1024) })],
  ])("answers 401 before reading %s", async (_name, raw) => {
    const r = await request(app)
      .put(`${BASE}/interview`)
      .set("content-type", "application/json")
      .send(raw);
    expect(r.status).toBe(401);
    expect(r.body).toEqual(unauthorized);
  });

  it("protects DELETE too", async () => {
    const r = await request(app).delete(BASE);
    expect(r.status).toBe(401);
  });

  it("does not reveal which internal routes exist", async () => {
    const r = await request(app).get("/internal/nope");
    expect(r.status).toBe(401);
  });
});
