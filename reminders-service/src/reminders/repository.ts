import { randomUUID } from "node:crypto";

import type Database from "better-sqlite3";

export type ReminderType = "follow_up" | "interview";

export interface Reminder {
  id: string;
  application_id: string;
  type: ReminderType;
  title: string;
  due_at: string;
  done: boolean;
}

export interface UpsertInput {
  applicationId: string;
  type: ReminderType;
  title: string;
  dueAt: string;
}

export interface ReminderRepository {
  listPending(): Reminder[];
  get(id: string): Reminder | undefined;
  setDone(id: string, done: boolean): Reminder | undefined;
  upsert(input: UpsertInput): Reminder;
  deleteByApplication(applicationId: string): number;
  deleteOne(applicationId: string, type: ReminderType): number;
}

interface ReminderRow {
  id: string;
  application_id: string;
  type: ReminderType;
  title: string;
  due_at: string;
  done: number;
}

const COLUMNS = "id, application_id, type, title, due_at, done";

function toReminder(row: ReminderRow): Reminder {
  return { ...row, done: row.done === 1 };
}

/** Acceso a la tabla reminders. Todo el SQL va parametrizado. */
export class SqliteReminderRepository implements ReminderRepository {
  constructor(private readonly db: Database.Database) {}

  listPending(): Reminder[] {
    return this.db
      .prepare<[], ReminderRow>(`SELECT ${COLUMNS} FROM reminders WHERE done = 0 ORDER BY due_at, id`)
      .all()
      .map(toReminder);
  }

  get(id: string): Reminder | undefined {
    const row = this.db.prepare<[string], ReminderRow>(`SELECT ${COLUMNS} FROM reminders WHERE id = ?`).get(id);
    return row ? toReminder(row) : undefined;
  }

  setDone(id: string, done: boolean): Reminder | undefined {
    const row = this.db
      .prepare<[number, string], ReminderRow>(`UPDATE reminders SET done = ? WHERE id = ? RETURNING ${COLUMNS}`)
      .get(done ? 1 : 0, id);
    return row ? toReminder(row) : undefined;
  }

  /**
   * Crea o actualiza el recordatorio de ese tipo para esa candidatura; conserva el id.
   * Si la fecha no cambia (p. ej. solo se renombró la oferta) conserva "hecho"; si cambia, lo reabre.
   * due_at se guarda siempre en UTC con el mismo formato, para que ordenar el texto sea ordenar en el tiempo.
   */
  upsert(input: UpsertInput): Reminder {
    const row = this.db
      .prepare<[string, string, string, string, string], ReminderRow>(
        `INSERT INTO reminders (id, application_id, type, title, due_at) VALUES (?, ?, ?, ?, ?)
         ON CONFLICT (application_id, type)
         DO UPDATE SET title = excluded.title, due_at = excluded.due_at,
                       done = CASE WHEN reminders.due_at = excluded.due_at THEN reminders.done ELSE 0 END
         RETURNING ${COLUMNS}`,
      )
      .get(randomUUID(), input.applicationId, input.type, input.title, new Date(input.dueAt).toISOString());
    if (!row) throw new Error("upsert no devolvió fila");
    return toReminder(row);
  }

  deleteByApplication(applicationId: string): number {
    return this.db.prepare("DELETE FROM reminders WHERE application_id = ?").run(applicationId).changes;
  }

  deleteOne(applicationId: string, type: ReminderType): number {
    return this.db
      .prepare("DELETE FROM reminders WHERE application_id = ? AND type = ?")
      .run(applicationId, type).changes;
  }
}
