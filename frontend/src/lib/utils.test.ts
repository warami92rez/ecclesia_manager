import { describe, expect, it } from "vitest";

import { cn } from "@/lib/utils";

describe("cn", () => {
  it("une clases y resuelve conflictos de Tailwind a favor de la última", () => {
    expect(cn("px-2", "px-4")).toBe("px-4");
  });

  it("ignora valores falsos", () => {
    expect(cn("a", false, null, undefined, "b")).toBe("a b");
  });
});
