import type { RequestHandler } from "express";

const LOOPBACK = new Set(["127.0.0.1", "localhost", "::1"]);

function hostname(host: string): string {
  const value = host.trim().toLowerCase();
  if (value.startsWith("[")) return value.includes("]") ? value.slice(1, value.indexOf("]")) : "";
  return value.split(":").length === 2 ? (value.split(":")[0] ?? "") : value;
}

/** La propia máquina o un nombre sin puntos (solo existe en una red local como la de Docker Compose). */
export function isLocalHost(host: string): boolean {
  const name = hostname(host);
  if (LOOPBACK.has(name)) return true;
  // "134744072" o "0x08080808" son IPs escritas sin puntos (8.8.8.8), no nombres de Docker.
  const numeric = /^\d+$/.test(name) || name.startsWith("0x");
  return name !== "" && !numeric && !name.includes(".") && !name.includes(":");
}

/** Frena el DNS rebinding: una web externa que resuelve su dominio a 127.0.0.1. Misma regla que offers-service. */
export const localHostOnly: RequestHandler = (req, res, next) => {
  if (isLocalHost(req.headers.host ?? "")) {
    next();
    return;
  }
  res.status(400).json({
    success: false,
    error: { code: "INVALID_HOST", message: "Este servicio solo acepta peticiones dirigidas a esta máquina" },
  });
};
