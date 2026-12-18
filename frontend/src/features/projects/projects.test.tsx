import { describe, expect, it } from "vitest";

import { emptyProjectForm, projectFormSchema, toProjectBody } from "@/features/projects/schemas";

describe("projectFormSchema", () => {
  const ok = { ...emptyProjectForm(), name: "Remodelación del templo" };

  it("exige el nombre", () => {
    expect(projectFormSchema.safeParse(emptyProjectForm()).success).toBe(false);
    expect(projectFormSchema.safeParse(ok).success).toBe(true);
  });

  it("la fecha límite no puede ser anterior al inicio", () => {
    const r = projectFormSchema.safeParse({
      ...ok,
      startDate: "2026-05-01",
      dueDate: "2026-04-01",
    });
    expect(r.success).toBe(false);
    expect(r.error?.issues[0]?.path).toEqual(["dueDate"]);
  });

  it("la meta pide tipo y valor juntos", () => {
    expect(projectFormSchema.safeParse({ ...ok, targetKind: "budget" }).success).toBe(false);
    expect(projectFormSchema.safeParse({ ...ok, targetAmount: "500000" }).success).toBe(false);
    const full = { ...ok, targetKind: "budget" as const, targetAmount: "500000" };
    expect(projectFormSchema.safeParse(full).success).toBe(true);
    expect(toProjectBody(full).target_amount).toBe("500000");
  });
});
