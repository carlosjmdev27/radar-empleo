import { createApp } from "./app.js";
import { ConfigError, loadConfig } from "./config.js";
import { openDatabase } from "./db.js";
import { listenLocal } from "./listen.js";

try {
  const config = loadConfig(process.env);
  const db = openDatabase(config.dbPath);
  await listenLocal(createApp({ db, config }), config.port, config.host);
  console.log(`reminders-service escuchando en http://${config.host}:${String(config.port)}`);
} catch (error) {
  console.error(error instanceof ConfigError ? error.message : `No se pudo arrancar: ${String(error)}`);
  process.exit(1);
}
