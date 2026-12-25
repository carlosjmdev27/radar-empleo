import { afterEach, describe, expect, it } from "vitest";
import type { Status } from "../src/api/types";
import { fitPoints, localToIso, nextActions } from "../src/application";

const labels = (status: Status) => nextActions(status).map((a) => `${a.status}:${a.label}`);

describe("nextActions (misma tabla que app/core/applications.py)", () => {
  it.each<[Status, string[]]>([
    ["saved", ["sent:Marcar como enviada", "rejected:Descartar"]],
    ["sent", ["interview:Tengo entrevista", "rejected:Descartar"]],
    ["interview", ["interview:Cambiar fecha de la entrevista", "offer_received:Me han hecho una oferta", "rejected:Descartar"]],
    ["offer_received", []],
    ["rejected", []],
  ])("%s", (status, expected) => {
    expect(labels(status)).toEqual(expected);
  });

  it("las que van a entrevista piden fecha", () => {
    expect(nextActions("sent").find((a) => a.status === "interview")?.needsDate).toBe(true);
    expect(nextActions("saved").every((a) => a.needsDate !== true)).toBe(true);
  });
});

describe("localToIso", () => {
  const originalTz = process.env.TZ;
  afterEach(() => {
    // Asignar undefined dejaría el texto "undefined": si no estaba, se borra.
    if (originalTz === undefined) delete process.env.TZ;
    else process.env.TZ = originalTz;
  });

  it("pasa la hora local a UTC y representa el mismo instante", () => {
    process.env.TZ = "Europe/Madrid";
    expect(localToIso("2027-01-14T10:00")).toBe("2027-01-14T09:00:00.000Z");
  });

  it("una hora que no existe por el cambio de horario coincide con la que interpreta el navegador", () => {
    process.env.TZ = "Europe/Madrid";
    // El 28-3-2027 a las 02:00 se pasa a las 03:00: las 02:30 no existen.
    const iso = localToIso("2027-03-28T02:30");
    expect(new Date(iso).getTime()).toBe(new Date("2027-03-28T02:30").getTime());
  });
});

describe("fitPoints", () => {
  it("obligatorio vale 2, deseable 1 y a medias la mitad", () => {
    expect(
      fitPoints([
        { name: "python", kind: "required", status: "met" },
        { name: "sql", kind: "required", status: "partial" },
        { name: "docker", kind: "desirable", status: "missing" },
      ]),
    ).toEqual({ obtained: 3, possible: 5 });
  });
});
