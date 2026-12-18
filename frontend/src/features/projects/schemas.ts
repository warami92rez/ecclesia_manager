import { z } from "zod";

import type { Project, ProjectBody, ProjectStatus } from "@/features/projects/api/use-projects";
import { MONEY_ERROR, parseMoneyInput } from "@/lib/money";

export const STATUS_LABEL: Record<ProjectStatus, string> = {
  planned: "Planeado",
  active: "En curso",
  on_hold: "En pausa",
  completed: "Terminado",
  cancelled: "Cancelado",
};

export const STATUS_ORDER: readonly ProjectStatus[] = [
  "planned",
  "active",
  "on_hold",
  "completed",
  "cancelled",
];

export const TARGET_KIND_LABEL = {
  budget: "Presupuesto",
  fundraising_goal: "Meta de recaudo",
} as const;

const DATE = /^\d{4}-\d{2}-\d{2}$/;

export const projectFormSchema = z
  .object({
    name: z.string().trim().min(1, "Escriba el nombre.").max(160, "Máximo 160 caracteres."),
    description: z.string().max(4000, "Máximo 4000 caracteres."),
    objective: z.string().max(2000, "Máximo 2000 caracteres."),
    ownerId: z.string(),
    startDate: z.string(),
    dueDate: z.string(),
    targetKind: z.enum(["", "budget", "fundraising_goal"]),
    targetAmount: z.string(),
  })
  .superRefine((v, ctx) => {
    if (v.startDate && !DATE.test(v.startDate)) {
      ctx.addIssue({ code: "custom", path: ["startDate"], message: "La fecha no es válida." });
    }
    if (v.dueDate && !DATE.test(v.dueDate)) {
      ctx.addIssue({ code: "custom", path: ["dueDate"], message: "La fecha no es válida." });
    }
    if (v.startDate && v.dueDate && DATE.test(v.startDate) && DATE.test(v.dueDate)) {
      if (v.dueDate < v.startDate) {
        ctx.addIssue({
          code: "custom",
          path: ["dueDate"],
          message: "La fecha límite no puede ser anterior al inicio.",
        });
      }
    }
    if (v.targetKind && !v.targetAmount.trim()) {
      ctx.addIssue({ code: "custom", path: ["targetAmount"], message: "Escriba el valor." });
    }
    if (!v.targetKind && v.targetAmount.trim()) {
      ctx.addIssue({ code: "custom", path: ["targetKind"], message: "Elija el tipo de meta." });
    }
    if (v.targetAmount.trim() && parseMoneyInput(v.targetAmount) === null) {
      ctx.addIssue({ code: "custom", path: ["targetAmount"], message: MONEY_ERROR });
    }
  });

export type ProjectFormValues = z.infer<typeof projectFormSchema>;

export function emptyProjectForm(): ProjectFormValues {
  return {
    name: "",
    description: "",
    objective: "",
    ownerId: "",
    startDate: "",
    dueDate: "",
    targetKind: "",
    targetAmount: "",
  };
}

export function toProjectBody(v: ProjectFormValues): ProjectBody {
  return {
    name: v.name.trim(),
    description: v.description.trim() || null,
    objective: v.objective.trim() || null,
    owner_membership_id: v.ownerId || null,
    start_date: v.startDate || null,
    due_date: v.dueDate || null,
    target_kind: v.targetKind || null,
    target_amount: v.targetKind ? parseMoneyInput(v.targetAmount) : null,
  };
}

export function fromProject(p: Project): ProjectFormValues {
  return {
    name: p.name,
    description: p.description ?? "",
    objective: p.objective ?? "",
    ownerId: p.owner?.id ?? "",
    startDate: p.start_date ?? "",
    dueDate: p.due_date ?? "",
    targetKind: p.target_kind ?? "",
    // «1250000.00» → «1250000»: sin ceros de relleno al editar.
    targetAmount: p.target_amount ? p.target_amount.replace(/\.00$/, "") : "",
  };
}
