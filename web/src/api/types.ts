// Copia de las respuestas de la API (snake_case, como las devuelve el servidor).

export type Status = "saved" | "sent" | "interview" | "offer_received" | "rejected";
export type RequirementKind = "required" | "desirable";
export type RequirementSource = "rules" | "ai" | "manual";
export type FitStatus = "met" | "partial" | "missing";
export type ReminderSync = "none" | "pending" | "synced";
export type Level = 1 | 2 | 3;

export interface Skill {
  id: string;
  name: string;
  level: Level;
}

export interface OfferSummary {
  id: string;
  title: string;
  company: string;
  status: Status;
  created_at: string;
  fit_score: number | null;
}

export interface Offer {
  id: string;
  title: string;
  company: string;
  url: string | null;
  description: string;
  created_at: string;
  updated_at: string;
}

export interface Requirement {
  id: string;
  name: string;
  kind: RequirementKind;
  source: RequirementSource;
}

export interface FitItem {
  name: string;
  kind: RequirementKind;
  status: FitStatus;
}

export interface Question {
  id: string;
  question: string;
  hint: string | null;
}

export interface Application {
  status: Status;
  interview_at: string | null;
  reminder_sync: ReminderSync;
  history: { status: Status; changed_at: string }[];
}

export interface OfferDetail extends Offer {
  application: Application;
  requirements: Requirement[];
  fit: { score: number | null; items: FitItem[] };
  questions: Question[];
}

export interface Analysis {
  source: Exclude<RequirementSource, "manual">;
  requirements: Requirement[];
}

export interface Reminder {
  id: string;
  application_id: string;
  type: "follow_up" | "interview";
  title: string;
  due_at: string;
  done: boolean;
}

export interface Stats {
  missing_requirements: { name: string; offers: number }[];
  applications_by_status: Record<Status, number>;
}

export interface OfferInput {
  title: string;
  company?: string;
  url?: string | null;
  description?: string;
}

export interface ApplicationInput {
  status: Status;
  interview_at?: string;
}
