import request from "supertest";
import { beforeEach, describe, expect, it } from "vitest";

import { createApp } from "../src/app.js";
import { openDatabase } from "../src/db.js";
import { SqliteReminderRepository } from "../src/reminders/repository.js";
import { testConfig } from "./helpers.js";

const APP_A = "11111111-1111-4111-8111-111111111111";
const UNKNOWN = "33333333-3333-4333-8333-333333333333";

interface Body {
  success: boolean;
  data?: unknown;
  error?: { code: string; details?: { field: string; message: string }[] };
}

let app: ReturnType<typeof createApp>;
let reminderId: string;

beforeEach(() => {
  const db = openDatabase(":memory:");
  reminderId = new SqliteReminderRepository(db).upsert({
    applicationId: APP_A,
    type: "follow_up",
    title: "Hacer seguimiento: Backend · Acme",
    dueAt: "2027-01-01T09:00:00.000Z",
  }).id;
  app = createApp({ db, config: testConfig() });
});

describe("GET /api/reminders", () => {
  it("lists pending reminders in snake_case", async () => {
    const r = await request(app).get("/api/reminders");
    expect(r.status).toBe(200);
    expect(r.body).toEqual({
      success: true,
      data: [
        {
          id: reminderId,
          application_id: APP_A,
          type: "follow_up",
          title: "Hacer seguimiento: Backend · Acme",
          due_at: "2027-01-01T09:00:00.000Z",
          done: false,
        },
      ],
    });
  });
});

describe("PATCH /api/reminders/:id", () => {
  it("marks it done and it disappears from the list", async () => {
    const r = await request(app).patch(`/api/reminders/${reminderId}`).send({ done: true });
    expect(r.status).toBe(200);
    expect((r.body as Body).data).toMatchObject({ id: reminderId, done: true });
    const list = await request(app).get("/api/reminders");
    expect((list.body as Body).data).toEqual([]);
  });

  it("rejects an id that is not a UUID with field details", async () => {
    const r = await request(app).patch("/api/reminders/not-a-uuid").send({ done: true });
    expect(r.status).toBe(400);
    const body = r.body as Body;
    expect(body.error?.code).toBe("VALIDATION_ERROR");
    expect(body.error?.details?.[0]?.field).toBe("id");
  });

  it("returns 404 for an unknown id", async () => {
    const r = await request(app).patch(`/api/reminders/${UNKNOWN}`).send({ done: true });
    expect(r.status).toBe(404);
    expect((r.body as Body).error?.code).toBe("REMINDER_NOT_FOUND");
  });

  it.each([
    ["an extra field", { done: true, title: "x" }],
    ["a non-boolean done", { done: "yes" }],
    ["a missing done", {}],
  ])("rejects %s", async (_name, payload) => {
    const r = await request(app).patch(`/api/reminders/${reminderId}`).send(payload);
    expect(r.status).toBe(400);
    expect((r.body as Body).error?.code).toBe("VALIDATION_ERROR");
  });
});
