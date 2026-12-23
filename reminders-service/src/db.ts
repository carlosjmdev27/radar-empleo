import { mkdirSync } from "node:fs";
import { dirname } from "node:path";

import Database from "better-sqlite3";

/** Cada posición es una versión del esquema; nunca se edita una ya publicada, se añade otra. */
const MIGRATIONS: readonly string[] = [
  `CREATE TABLE reminders (
     id TEXT PRIMARY KEY,
     application_id TEXT NOT NULL,
     type TEXT NOT NULL CHECK (type IN ('follow_up', 'interview')),
     title TEXT NOT NULL CHECK (length(title) > 0),
     due_at TEXT NOT NULL,
     done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
     UNIQUE (application_id, type)
   );
   CREATE INDEX idx_reminders_pending ON reminders (done, due_at);`,
];

/** Abre la BD, crea su carpeta si falta y la deja en la última versión del esquema. */
export function openDatabase(path: string): Database.Database {
  if (path !== ":memory:") mkdirSync(dirname(path), { recursive: true });
  const db = new Database(path);
  db.pragma("foreign_keys = ON");
  db.pragma("journal_mode = WAL");
  db.pragma("busy_timeout = 5000");
  migrate(db);
  return db;
}

function migrate(db: Database.Database): void {
  const current = Number(db.pragma("user_version", { simple: true }));
  MIGRATIONS.slice(current).forEach((sql, index) => {
    db.transaction(() => {
      db.exec(sql);
      db.pragma(`user_version = ${String(current + index + 1)}`);
    }).immediate();
  });
}
