import { describe, expect, it } from "vitest";

import type { MeetingDetail } from "@/features/meetings/api/use-meetings";
import {
  agreementFormSchema,
  emptyAgreementForm,
  emptyMeetingForm,
  fromMeeting,
  guestNames,
  meetingFormSchema,
  toAgreementBody,
  toMeetingBody,
} from "@/features/meetings/schemas";

const TZ = "America/Bogota";

describe("meetingFormSchema", () => {
  const ok = { ...emptyMeetingForm(), title: "Junta directiva", heldAt: "2027-01-10T10:00" };

  it("exige título y fecha", () => {
    expect(meetingFormSchema.safeParse(emptyMeetingForm()).success).toBe(false);
    expect(meetingFormSchema.safeParse(ok).success).toBe(true);
  });

  it("convierte la hora local de la iglesia a UTC y reúne a los asistentes", () => {
    const body = toMeetingBody(
      { ...ok, memberIds: ["m1"], guests: "Visitante\n  visitante \n\nOtra persona" },
      TZ,
    );
    expect(body.held_at).toBe("2027-01-10T15:00:00.000Z");
    expect(body.participants).toEqual([
      { membership_id: "m1" },
      { display_name: "Visitante" },
      { display_name: "Otra persona" },
    ]);
  });

  it("los invitados repetidos (sin importar mayúsculas) se cuentan una vez", () => {
    expect(guestNames("Ana\nANA\n ana ")).toEqual(["Ana"]);
  });

  it("al editar separa a quienes tienen cuenta de quienes no", () => {
    const meeting = {
      title: "Junta",
      held_at: "2027-01-10T15:00:00Z",
      development: null,
      decisions: "Se aprobó",
      participants: [
        { membership_id: "m1", display_name: "Ana" },
        { membership_id: null, display_name: "Visitante" },
      ],
    } as MeetingDetail;
    const values = fromMeeting(meeting, TZ);
    expect(values.heldAt).toBe("2027-01-10T10:00");
    expect(values.memberIds).toEqual(["m1"]);
    expect(values.guests).toBe("Visitante");
    expect(values.decisions).toBe("Se aprobó");
  });
});

describe("agreementFormSchema", () => {
  it("exige el acuerdo y valida la fecha", () => {
    expect(agreementFormSchema.safeParse(emptyAgreementForm()).success).toBe(false);
    const ok = { ...emptyAgreementForm(), title: "Cotizar el techo" };
    expect(agreementFormSchema.safeParse(ok).success).toBe(true);
    expect(agreementFormSchema.safeParse({ ...ok, dueDate: "10/01/2027" }).success).toBe(false);
    expect(toAgreementBody({ ...ok, dueDate: "2027-01-20" }).due_date).toBe("2027-01-20");
    expect(toAgreementBody(ok).owner_membership_id).toBeNull();
  });
});
