import type Database from "better-sqlite3";
import express from "express";
import helmet from "helmet";

import type { Config } from "./config.js";
import { errorHandler, notFoundHandler } from "./errors.js";
import { MAX_BODY } from "./limits.js";

export interface AppDeps {
  db: Database.Database;
  config: Config;
}

export function createApp(_deps: AppDeps): express.Express {
  const app = express();
  app.use(helmet());
  app.use(express.json({ limit: MAX_BODY }));

  app.get("/api/health", (_req, res) => {
    res.json({ success: true, data: { status: "ok" } });
  });

  app.use(notFoundHandler);
  app.use(errorHandler);
  return app;
}
