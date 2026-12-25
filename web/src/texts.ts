// Único sitio con los textos que ve el usuario: los valores internos de la API nunca se muestran.
import type { FitStatus, Level, RequirementKind, RequirementSource, Status } from "./api/types";

export const STATUS_LABEL: Record<Status, string> = {
  saved: "Guardada",
  sent: "Enviada",
  interview: "Entrevista",
  offer_received: "Oferta recibida",
  rejected: "Descartada",
};

export const LEVEL_LABEL: Record<Level, string> = { 1: "Básico", 2: "Intermedio", 3: "Avanzado" };

export const KIND_LABEL: Record<RequirementKind, string> = { required: "Obligatorio", desirable: "Deseable" };

export const FIT_LABEL: Record<FitStatus, string> = { met: "Lo tienes", partial: "A medias", missing: "Te falta" };

export const SOURCE_LABEL: Record<RequirementSource, string> = {
  rules: "con reglas",
  ai: "con IA",
  manual: "a mano",
};

export const NETWORK_ERROR_TEXT =
  "No se puede conectar con el servidor. Comprueba que los servicios están arrancados.";

export const UNKNOWN_ERROR_TEXT = "Algo ha fallado. Vuelve a intentarlo en unos segundos.";

const dateFormat = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "long", year: "numeric" });
const dateTimeFormat = new Intl.DateTimeFormat("es-ES", { dateStyle: "long", timeStyle: "short" });

export const formatDate = (iso: string): string => dateFormat.format(new Date(iso));
export const formatDateTime = (iso: string): string => dateTimeFormat.format(new Date(iso));
