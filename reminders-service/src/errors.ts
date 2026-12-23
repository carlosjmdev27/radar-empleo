import type { ErrorRequestHandler, RequestHandler } from "express";
import { ZodError } from "zod";

/** Error de dominio: el manejador global lo traduce a HTTP con el formato común. */
export class AppError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details?: unknown,
  ) {
    super(message);
  }
}

export function notFound(code: string, message: string): AppError {
  return new AppError(404, code, message);
}

function body(code: string, message: string, details?: unknown) {
  return { success: false, error: details === undefined ? { code, message } : { code, message, details } };
}

export const notFoundHandler: RequestHandler = (_req, res) => {
  res.status(404).json(body("NOT_FOUND", "Ruta no encontrada"));
};

interface BodyParserError {
  type: string;
  status: number;
}

/** Errores del lector de JSON de Express: traen un tipo y un estado 4xx. */
function isBodyParserError(err: unknown): err is BodyParserError {
  return (
    typeof err === "object" &&
    err !== null &&
    "type" in err &&
    typeof err.type === "string" &&
    "status" in err &&
    typeof err.status === "number"
  );
}

export const errorHandler: ErrorRequestHandler = (err: unknown, _req, res, _next) => {
  if (err instanceof AppError) {
    res.status(err.status).json(body(err.code, err.message, err.details));
    return;
  }
  if (err instanceof URIError) {
    // Un parámetro de la URL mal codificado (p. ej. %ZZ) es un error del cliente, no del servidor.
    res.status(400).json(body("VALIDATION_ERROR", "La URL no es válida"));
    return;
  }
  if (err instanceof ZodError) {
    const details = err.issues.map((issue) => ({ field: issue.path.join("."), message: issue.message }));
    res.status(400).json(body("VALIDATION_ERROR", "Datos no válidos", details));
    return;
  }
  if (isBodyParserError(err) && err.type === "entity.too.large") {
    res.status(413).json(body("PAYLOAD_TOO_LARGE", "La petición es demasiado grande"));
    return;
  }
  if (isBodyParserError(err) && err.type === "entity.parse.failed") {
    res.status(400).json(body("VALIDATION_ERROR", "El cuerpo no es un JSON válido"));
    return;
  }
  if (isBodyParserError(err) && err.status === 415) {
    res.status(415).json(body("UNSUPPORTED_MEDIA_TYPE", "Tipo de contenido no soportado"));
    return;
  }
  if (isBodyParserError(err) && err.status >= 400 && err.status < 500) {
    res.status(400).json(body("VALIDATION_ERROR", "Petición no válida"));
    return;
  }
  console.error("Error no controlado", err);
  res.status(500).json(body("INTERNAL_ERROR", "Error interno del servidor"));
};
