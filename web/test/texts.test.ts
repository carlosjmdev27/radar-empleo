import { describe, expect, it } from "vitest";
import { formatDate, formatDateTime, STATUS_LABEL } from "../src/texts";

describe("textos", () => {
  it("STATUS_LABEL cubre los 5 estados sin mostrar el valor interno", () => {
    const statuses = ["saved", "sent", "interview", "offer_received", "rejected"] as const;
    expect(Object.keys(STATUS_LABEL).sort()).toEqual([...statuses].sort());
    for (const status of statuses) {
      expect(STATUS_LABEL[status].toLowerCase()).not.toContain(status);
    }
  });

  it("formatDate usa el año y el mes en español", () => {
    const text = formatDate("2027-01-14T09:00:00Z");
    expect(text).toContain("2027");
    expect(text).toContain("enero");
  });

  it("formatDateTime incluye la hora", () => {
    expect(formatDateTime("2027-01-14T09:00:00Z")).toMatch(/\d{1,2}:\d{2}/);
  });
});
