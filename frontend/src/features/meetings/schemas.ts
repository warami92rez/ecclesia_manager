import { z } from "zod";

import type {
  AgreementBody,
  AgreementStatus,
  MeetingBody,
  MeetingDetail,
  MeetingStatus,
} from "@/features/meetings/api/use-meetings";
import { isoToLocal, localToIso } from "@/lib/datetime";

export const MEETING_STATUS_LABEL: Record<MeetingStatus, string> = {
  draft: "Borrador",
  approved: "Aprobada",
};

export const AGREEMENT_STATUS_LABEL: Record<AgreementStatus, string> = {
  open: "Pendiente",
  in_progress: "En curso",
  completed: "Cumplido",
  cancelled: "Cancelado",
};

export const AGREEMENT_STATUS_ORDER: readonly AgreementStatus[] = [
  "open",
  "in_progress",
  "completed",
  "cancelled",
];

const DATE = /^\d{4}-\d{2}-\d{2}$/;

export const meetingFormSchema = z.object({
  title: z.string().trim().min(1, "Escriba el título.").max(200, "Máximo 200 caracteres."),
  heldAt: z.string().min(1, "Indique la fecha y la hora."),
  development: z.string().max(20000, "Máximo 20000 caracteres."),
  decisions: z.string().max(20000, "Máximo 20000 caracteres."),
  memberIds: z.array(z.string()),
  /** Asistentes que no tienen acceso a la plataforma: uno por línea. */
  guests: z.string().max(4000, "Máximo 4000 caracteres."),
});
export type MeetingFormValues = z.infer<typeof meetingFormSchema>;

export function emptyMeetingForm(): MeetingFormValues {
  return { title: "", heldAt: "", development: "", decisions: "", memberIds: [], guests: "" };
}

export function guestNames(text: string): string[] {
  const seen = new Set<string>();
  const names: string[] = [];
  for (const line of text.split("\n")) {
    const name = line.trim();
    if (name && !seen.has(name.toLowerCase())) {
      seen.add(name.toLowerCase());
      names.push(name);
    }
  }
  return names;
}

export function toMeetingBody(v: MeetingFormValues, timeZone: string): MeetingBody {
  return {
    title: v.title.trim(),
    held_at: localToIso(v.heldAt, timeZone) ?? v.heldAt,
    development: v.development.trim() || null,
    decisions: v.decisions.trim() || null,
    participants: [
      ...v.memberIds.map((membership_id) => ({ membership_id })),
      ...guestNames(v.guests).map((display_name) => ({ display_name })),
    ],
  };
}

export function fromMeeting(m: MeetingDetail, timeZone: string): MeetingFormValues {
  return {
    title: m.title,
    heldAt: isoToLocal(m.held_at, timeZone),
    development: m.development ?? "",
    decisions: m.decisions ?? "",
    memberIds: m.participants.flatMap((p) => (p.membership_id ? [p.membership_id] : [])),
    guests: m.participants
      .filter((p) => !p.membership_id)
      .map((p) => p.display_name)
      .join("\n"),
  };
}

export const agreementFormSchema = z.object({
  title: z.string().trim().min(1, "Escriba el acuerdo.").max(200, "Máximo 200 caracteres."),
  description: z.string().max(4000, "Máximo 4000 caracteres."),
  ownerId: z.string(),
  dueDate: z.string().refine((v) => v === "" || DATE.test(v), "La fecha no es válida."),
});
export type AgreementFormValues = z.infer<typeof agreementFormSchema>;

export function emptyAgreementForm(): AgreementFormValues {
  return { title: "", description: "", ownerId: "", dueDate: "" };
}

export function toAgreementBody(v: AgreementFormValues): AgreementBody {
  return {
    title: v.title.trim(),
    description: v.description.trim() || null,
    owner_membership_id: v.ownerId || null,
    due_date: v.dueDate || null,
  };
}

export const followUpSchema = z.object({
  body: z.string().trim().min(1, "Escriba la novedad.").max(4000, "Máximo 4000 caracteres."),
  status: z.string(),
});
export type FollowUpValues = z.infer<typeof followUpSchema>;
