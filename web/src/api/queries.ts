import { useQuery } from "@tanstack/react-query";
import { api } from "./client";

/** Recordatorios pendientes: la página y el contador del menú comparten esta caché. */
export const useReminders = () => useQuery({ queryKey: ["reminders"], queryFn: api.listReminders });
