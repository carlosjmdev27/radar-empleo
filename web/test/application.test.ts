import { describe, expect, it } from "vitest";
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
  it("añade el desfase local y representa el mismo instante", () => {
    const iso = localToIso("2027-01-14T10:00");
    expect(iso).toMatch(/^2027-01-14T10:00:00[+-]\d{2}:\d{2}$/);
    expect(new Date(iso).getTime()).toBe(new Date(2027, 0, 14, 10, 0).getTime());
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
