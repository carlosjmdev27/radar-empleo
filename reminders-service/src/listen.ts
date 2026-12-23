import type { Server } from "node:http";

import type { Express } from "express";

/**
 * Arranca el servidor solo en 127.0.0.1 (la app no tiene login y no debe verse desde la red).
 * Rechaza la promesa si no puede escuchar (p. ej. puerto ocupado), en vez de fingir que arrancó.
 */
export function listenLocal(app: Express, port: number): Promise<Server> {
  return new Promise((resolve, reject) => {
    const server = app.listen(port, "127.0.0.1", (error?: Error) => {
      if (error) {
        reject(error);
        return;
      }
      resolve(server);
    });
  });
}
