import Database from "better-sqlite3";

import { createApp } from "./app.js";
import { ConfigError, loadConfig } from "./config.js";
import { listenLocal } from "./listen.js";

try {
  const config = loadConfig(process.env);
  const db = new Database(config.dbPath);
  await listenLocal(createApp({ db, config }), config.port);
  console.log(`reminders-service escuchando en http://127.0.0.1:${String(config.port)}`);
} catch (error) {
  console.error(error instanceof ConfigError ? error.message : `No se pudo arrancar: ${String(error)}`);
  process.exit(1);
}
