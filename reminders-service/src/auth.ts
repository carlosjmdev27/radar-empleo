import { createHash, timingSafeEqual } from "node:crypto";

import type { RequestHandler } from "express";

import { AppError } from "./errors.js";

function sha256(value: string): Buffer {
  return createHash("sha256").update(value, "utf8").digest();
}

/**
 * Solo deja pasar a quien envía la clave compartida en X-Internal-Key.
 * Compara los hash SHA-256 en tiempo constante: tarda lo mismo acierte o falle,
 * y como los hash miden siempre 32 bytes, tampoco se filtra la longitud de la clave.
 */
export function requireInternalKey(expected: string): RequestHandler {
  const expectedHash = sha256(expected);
  return (req, _res, next) => {
    const received = req.get("X-Internal-Key") ?? "";
    if (received.length === 0 || !timingSafeEqual(sha256(received), expectedHash)) {
      next(new AppError(401, "UNAUTHORIZED", "No autorizado"));
      return;
    }
    next();
  };
}
