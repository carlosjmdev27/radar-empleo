import { NETWORK_ERROR_TEXT, UNKNOWN_ERROR_TEXT } from "../texts";
import type {
  Analysis,
  Application,
  ApplicationInput,
  Level,
  Offer,
  OfferDetail,
  OfferInput,
  OfferSummary,
  Question,
  Reminder,
  Requirement,
  RequirementKind,
  Skill,
  Stats,
} from "./types";

/** Error de validación de un campo: "body.url" llega como field "url". */
export interface FieldError {
  field: string;
  message: string;
}

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly status: number,
    readonly fields: FieldError[] = [],
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const GENERIC_HTTP_CODES = new Set(["HTTP_ERROR", "NOT_FOUND", "METHOD_NOT_ALLOWED"]);

interface Envelope {
  success?: boolean;
  data?: unknown;
  error?: { code?: unknown; message?: unknown; details?: unknown };
}

async function readEnvelope(response: Response): Promise<Envelope | null> {
  try {
    const body: unknown = await response.json();
    return typeof body === "object" && body !== null ? body : null;
  } catch {
    return null;
  }
}

function fieldErrors(details: unknown): FieldError[] {
  if (!Array.isArray(details)) return [];
  return details.flatMap((item: unknown) => {
    if (typeof item !== "object" || item === null) return [];
    const { field, message } = item as { field?: unknown; message?: unknown };
    if (typeof field !== "string" || typeof message !== "string") return [];
    return [{ field: field.replace(/^body\./, ""), message }];
  });
}

/** "Datos no válidos" no dice qué corregir: se añade el primer detalle ("No puede estar vacío"). */
function withDetail(message: string, fields: FieldError[]): string {
  return fields[0] ? `${message}: ${fields[0].message}` : message;
}

/** Llama a la API en el mismo origen y devuelve `data`; cualquier fallo es un ApiError en español. */
export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    const headers = new Headers(init.headers);
    headers.set("Accept", "application/json");
    if (init.body !== undefined) headers.set("Content-Type", "application/json");
    response = await fetch(path, { ...init, headers });
  } catch {
    throw new ApiError("NETWORK_ERROR", NETWORK_ERROR_TEXT, 0);
  }
  if (response.status === 204) return undefined as T;

  const body = await readEnvelope(response);
  if (response.ok && body?.success === true) return body.data as T;

  const { code, message, details } = body?.error ?? {};
  if (typeof code === "string" && typeof message === "string") {
    // Los errores HTTP genéricos del framework llegan en inglés ("Not Found"): no se muestran.
    const fields = fieldErrors(details);
    const text = GENERIC_HTTP_CODES.has(code) ? UNKNOWN_ERROR_TEXT : withDetail(message, fields);
    throw new ApiError(code, text, response.status, fields);
  }
  // Sin respuesta de la API (proxy sin servicio detrás, HTML de error…).
  throw new ApiError("NETWORK_ERROR", NETWORK_ERROR_TEXT, response.status);
}

/** Texto para el usuario de cualquier error (los que no son de la API, genérico y en español). */
export const errorText = (error: unknown): string =>
  error instanceof ApiError ? error.message : UNKNOWN_ERROR_TEXT;

const send = <T>(method: string, path: string, body?: unknown) =>
  request<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

const offer = (id: string) => `/api/offers/${encodeURIComponent(id)}`;

export const api = {
  listOffers: () => request<OfferSummary[]>("/api/offers"),
  getOffer: (id: string) => request<OfferDetail>(offer(id)),
  createOffer: (input: OfferInput) => send<Offer>("POST", "/api/offers", input),
  updateOffer: (id: string, input: Partial<OfferInput>) => send<Offer>("PATCH", offer(id), input),
  deleteOffer: (id: string) => send<undefined>("DELETE", offer(id)),
  analyzeOffer: (id: string) => send<Analysis>("POST", `${offer(id)}/analysis`),
  addRequirement: (id: string, input: { name: string; kind: RequirementKind }) =>
    send<Requirement>("POST", `${offer(id)}/requirements`, input),
  removeRequirement: (id: string, requirementId: string) =>
    send<undefined>("DELETE", `${offer(id)}/requirements/${encodeURIComponent(requirementId)}`),
  changeApplication: (id: string, input: ApplicationInput) =>
    send<Application>("PUT", `${offer(id)}/application`, input),
  generateQuestions: (id: string) => send<{ questions: Question[] }>("POST", `${offer(id)}/questions`),
  retryReminderSync: () => send<{ synced: number; failed: number }>("POST", "/api/reminder-sync"),
  listSkills: () => request<Skill[]>("/api/skills"),
  createSkill: (input: { name: string; level: Level }) => send<Skill>("POST", "/api/skills", input),
  updateSkill: (id: string, input: { name?: string; level?: Level }) =>
    send<Skill>("PATCH", `/api/skills/${encodeURIComponent(id)}`, input),
  deleteSkill: (id: string) => send<undefined>("DELETE", `/api/skills/${encodeURIComponent(id)}`),
  getStats: () => request<Stats>("/api/stats"),
  listReminders: () => request<Reminder[]>("/api/reminders"),
  markReminderDone: (id: string) =>
    send<Reminder>("PATCH", `/api/reminders/${encodeURIComponent(id)}`, { done: true }),
};
