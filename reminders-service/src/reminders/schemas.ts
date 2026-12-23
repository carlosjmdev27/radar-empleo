import { z } from "zod";

export const reminderIdParams = z.object({ id: z.uuid({ error: "Debe ser un UUID" }) });

export const patchReminderBody = z.strictObject({
  done: z.boolean({ error: "Debe ser true o false" }),
});
