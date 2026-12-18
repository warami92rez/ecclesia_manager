import { describe, expect, it } from "vitest";

import { parseMoneyInput } from "@/lib/money";

describe("parseMoneyInput", () => {
  it.each([
    ["1250000", "1250000"],
    ["1250000.5", "1250000.5"],
    ["1250000,50", "1250000.50"],
    ["  300  ", "300"],
    ["0,01", "0.01"],
  ])("acepta %s", (input, expected) => {
    expect(parseMoneyInput(input)).toBe(expected);
  });

  it.each(["", "0", "0,00", "-5", "1.250.000", "1,250,000", "12.345", "abc", "1e3", "1 000"])(
    "rechaza «%s»",
    (input) => {
      expect(parseMoneyInput(input)).toBeNull();
    },
  );

  it("no admite más de 12 enteros (NUMERIC(14,2))", () => {
    expect(parseMoneyInput("1234567890123")).toBeNull();
    expect(parseMoneyInput("123456789012")).toBe("123456789012");
  });
});
