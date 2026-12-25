import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { afterEach, describe, expect, it } from "vitest";

import { openDatabase } from "../src/db.js";
import { SqliteReminderRepository } from "../src/reminders/repository.js";

const APP_A = "11111111-1111-4111-8111-111111111111";
const APP_B = "22222222-2222-4222-8222-222222222222";

let dir: string | undefined;

afterEach(() => {
  if (dir) rmSync(dir, { recursive: true, force: true });
  dir = undefined;
});

describe("openDatabase", () => {
  it("creates the folder and applies pragmas and migrations", () => {
    dir = mkdtempSync(join(tmpdir(), "reminders-"));
    const db = openDatabase(join(dir, "nested", "r.sqlite"));
    expect(db.pragma("foreign_keys", { simple: true })).toBe(1);
    expect(db.pragma("journal_mode", { simple: true })).toBe("wal");
    // busy_timeout = 5000 coincide con el valor por defecto de better-sqlite3: no prueba nada
    // por sí solo, así que solo se comprueban los que cambian respecto al defecto de SQLite.
    expect(db.pragma("user_version", { simple: true })).toBe(1);
    db.close();
  });

  it("is idempotent when opened twice", () => {
    dir = mkdtempSync(join(tmpdir(), "reminders-"));
    const path = join(dir, "r.sqlite");
    openDatabase(path).close();
    const db = openDatabase(path);
    expect(db.pragma("user_version", { simple: true })).toBe(1);
    db.close();
  });

  it("rejects an invalid type and an empty title", () => {
    const db = openDatabase(":memory:");
    const insert = db.prepare(
      "INSERT INTO reminders (id, application_id, type, title, due_at) VALUES (?, ?, ?, ?, ?)",
    );
    expect(() => insert.run("x1", APP_A, "party", "t", "2027-01-01T00:00:00.000Z")).toThrow(/CHECK/);
    expect(() => insert.run("x2", APP_A, "interview", "", "2027-01-01T00:00:00.000Z")).toThrow(/CHECK/);
  });

  it("allows one reminder per application and type, and done only 0 or 1", () => {
    const db = openDatabase(":memory:");
    const insert = db.prepare(
      "INSERT INTO reminders (id, application_id, type, title, due_at, done) VALUES (?, ?, ?, ?, ?, ?)",
    );
    insert.run("x1", APP_A, "interview", "t", "2027-01-01T00:00:00.000Z", 0);
    expect(() => insert.run("x2", APP_A, "interview", "t", "2027-01-01T00:00:00.000Z", 0)).toThrow(/UNIQUE/);
    expect(() => insert.run("x3", APP_B, "interview", "t", "2027-01-01T00:00:00.000Z", 2)).toThrow(/CHECK/);
  });

  it("lists pending reminders through the index", () => {
    const db = openDatabase(":memory:");
    const plan = db
      .prepare("EXPLAIN QUERY PLAN SELECT id FROM reminders WHERE done = 0 ORDER BY due_at, id")
      .all() as { detail: string }[];
    expect(plan.map((row) => row.detail).join(" ")).toContain("idx_reminders_pending");
  });
});

describe("SqliteReminderRepository", () => {
  function repo() {
    return new SqliteReminderRepository(openDatabase(":memory:"));
  }

  it("upsert twice keeps one row, same id, new title, and reopens it", () => {
    const r = repo();
    const first = r.upsert({ applicationId: APP_A, type: "follow_up", title: "Viejo", dueAt: "2027-01-01T09:00:00.000Z" });
    r.setDone(first.id, true);
    const second = r.upsert({ applicationId: APP_A, type: "follow_up", title: "Nuevo", dueAt: "2027-01-02T09:00:00.000Z" });
    expect(second).toEqual({ ...first, title: "Nuevo", due_at: "2027-01-02T09:00:00.000Z", done: false });
    expect(r.listPending()).toHaveLength(1);
  });

  it("upsert with the same due_at keeps done and updates the title", () => {
    const r = repo();
    const first = r.upsert({ applicationId: APP_A, type: "follow_up", title: "Viejo", dueAt: "2027-01-01T10:00:00+01:00" });
    r.setDone(first.id, true);
    // Mismo instante escrito en otra zona: cuenta como la misma fecha.
    const second = r.upsert({ applicationId: APP_A, type: "follow_up", title: "Nuevo", dueAt: "2027-01-01T09:00:00Z" });
    expect(second).toEqual({ ...first, title: "Nuevo", done: true });
    expect(r.listPending()).toHaveLength(0);
  });

  it("deleteOne removes only that type of that application", () => {
    const r = repo();
    r.upsert({ applicationId: APP_A, type: "follow_up", title: "a", dueAt: "2027-01-01T09:00:00.000Z" });
    r.upsert({ applicationId: APP_A, type: "interview", title: "b", dueAt: "2027-01-01T09:00:00.000Z" });
    r.upsert({ applicationId: APP_B, type: "follow_up", title: "c", dueAt: "2027-01-01T09:00:00.000Z" });
    expect(r.deleteOne(APP_A, "follow_up")).toBe(1);
    expect(r.deleteOne(APP_A, "follow_up")).toBe(0);
    expect(r.listPending().map((x) => x.title)).toEqual(["b", "c"]);
  });

  it("listPending excludes done and orders by due_at", () => {
    const r = repo();
    const late = r.upsert({ applicationId: APP_A, type: "follow_up", title: "Tarde", dueAt: "2027-03-01T09:00:00.000Z" });
    const early = r.upsert({ applicationId: APP_B, type: "interview", title: "Pronto", dueAt: "2027-01-01T09:00:00.000Z" });
    const done = r.upsert({ applicationId: APP_B, type: "follow_up", title: "Hecho", dueAt: "2026-12-01T09:00:00.000Z" });
    r.setDone(done.id, true);
    expect(r.listPending().map((x) => x.id)).toEqual([early.id, late.id]);
  });

  it("stores due_at in UTC so mixed offsets sort chronologically", () => {
    const r = repo();
    const utc = r.upsert({ applicationId: APP_A, type: "follow_up", title: "UTC", dueAt: "2027-01-01T09:00:00Z" });
    const madrid = r.upsert({ applicationId: APP_B, type: "interview", title: "Offset", dueAt: "2027-01-01T10:00:00+02:00" });
    expect(madrid.due_at).toBe("2027-01-01T08:00:00.000Z");
    expect(utc.due_at).toBe("2027-01-01T09:00:00.000Z");
    expect(r.listPending().map((x) => x.title)).toEqual(["Offset", "UTC"]);
  });

  it("rejects an unparseable due_at", () => {
    expect(() => repo().upsert({ applicationId: APP_A, type: "follow_up", title: "x", dueAt: "mañana" })).toThrow(RangeError);
  });

  it("deleteByApplication removes only that application and returns the count", () => {
    const r = repo();
    r.upsert({ applicationId: APP_A, type: "follow_up", title: "a", dueAt: "2027-01-01T09:00:00.000Z" });
    r.upsert({ applicationId: APP_A, type: "interview", title: "b", dueAt: "2027-01-01T09:00:00.000Z" });
    r.upsert({ applicationId: APP_B, type: "interview", title: "c", dueAt: "2027-01-01T09:00:00.000Z" });
    expect(r.deleteByApplication(APP_A)).toBe(2);
    expect(r.listPending()).toHaveLength(1);
  });

  it("get and setDone return undefined for an unknown id", () => {
    const r = repo();
    expect(r.get("33333333-3333-4333-8333-333333333333")).toBeUndefined();
    expect(r.setDone("33333333-3333-4333-8333-333333333333", true)).toBeUndefined();
  });
});
