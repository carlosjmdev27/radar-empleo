import { Router } from "express";

import { AppError } from "../errors.js";
import type { ReminderRepository } from "./repository.js";
import { patchReminderBody, reminderIdParams } from "./schemas.js";

/** Rutas que usa el frontend: ver pendientes y marcar uno como hecho. */
export function publicRoutes(repo: ReminderRepository): Router {
  const router = Router();

  router.get("/", (_req, res) => {
    res.json({ success: true, data: repo.listPending() });
  });

  router.patch("/:id", (req, res) => {
    const { id } = reminderIdParams.parse(req.params);
    const { done } = patchReminderBody.parse(req.body);
    const reminder = repo.setDone(id, done);
    if (!reminder) throw new AppError(404, "REMINDER_NOT_FOUND", "Recordatorio no encontrado");
    res.json({ success: true, data: reminder });
  });

  return router;
}
