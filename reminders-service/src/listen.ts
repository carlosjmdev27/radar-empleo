import type { Server } from "node:http";

import type { Express } from "express";

import type { ListenHost } from "./config.js";

/**
 * Arranca el servidor en 127.0.0.1 (la app no tiene login y no debe verse desde la red), o en
 * 0.0.0.0 dentro de Docker, donde solo lo ve la red interna de Compose (el puerto no se publica).
 * Rechaza la promesa si no puede escuchar (p. ej. puerto ocupado), en vez de fingir que arrancó.
 */
export function listenLocal(app: Express, port: number, host: ListenHost): Promise<Server> {
  return new Promise((resolve, reject) => {
    const server = app.listen(port, host, (error?: Error) => {
      if (error) {
        reject(error);
        return;
      }
      resolve(server);
    });
  });
}
