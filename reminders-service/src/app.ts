import type Database from "better-sqlite3";
import express from "express";
import helmet from "helmet";

import { requireInternalKey } from "./auth.js";
import type { Config } from "./config.js";
import { errorHandler, notFoundHandler } from "./errors.js";
import { localHostOnly } from "./hosts.js";
import { MAX_BODY } from "./limits.js";
import { internalRoutes } from "./reminders/internalRoutes.js";
import { publicRoutes } from "./reminders/publicRoutes.js";
import { SqliteReminderRepository } from "./reminders/repository.js";

export interface AppDeps {
  db: Database.Database;
  config: Config;
}

export function createApp({ db, config }: AppDeps): express.Express {
  const app = express();
  const reminders = new SqliteReminderRepository(db);
  app.use(helmet());
  app.use(localHostOnly);
  // /internal va antes que el lector de JSON: sin la clave no se lee el cuerpo ni se revela qué rutas existen.
  app.use(
    "/internal",
    requireInternalKey(config.internalApiKey),
    express.json({ limit: MAX_BODY }),
    internalRoutes(reminders),
  );
  app.use(express.json({ limit: MAX_BODY }));

  app.get("/api/health", (_req, res) => {
    res.json({ success: true, data: { status: "ok" } });
  });

  app.use("/api/reminders", publicRoutes(reminders));

  app.use(notFoundHandler);
  app.use(errorHandler);
  return app;
}
