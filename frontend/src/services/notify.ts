import { toast } from "sonner";

import { problemMessage } from "@/features/auth/problem";

/** Muestra un error de la API como aviso, con el mensaje en español del código de problema. */
export function notifyApiError(error: unknown): void {
  toast.error(problemMessage(error));
}

export function notifySuccess(message: string): void {
  toast.success(message);
}
