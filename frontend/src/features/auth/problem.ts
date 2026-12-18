/** Traduce los errores de la API (application/problem+json) a mensajes para la persona usuaria. */
const MESSAGES: Record<string, string> = {
  invalid_credentials: "Correo o contraseña incorrectos.",
  too_many_attempts: "Demasiados intentos fallidos. Espere unos minutos e intente de nuevo.",
  invalid_reset_token:
    "El enlace no es válido o ya fue usado. Pida a la persona administradora uno nuevo.",
  csrf_origin_missing: "No se pudo verificar la solicitud. Recargue la página e intente de nuevo.",
  csrf_origin_mismatch: "No se pudo verificar la solicitud. Recargue la página e intente de nuevo.",
  csrf_token_invalid: "Su sesión cambió. Recargue la página e intente de nuevo.",
  organization_forbidden: "No pertenece a esa iglesia.",
  forbidden: "No tiene permiso para realizar esta acción.",
  organization_required: "Elija una iglesia para continuar.",
  not_authenticated: "Su sesión terminó. Inicie sesión de nuevo.",
  not_found: "No se encontró lo que buscaba. Puede que ya no exista.",
  wrong_current_password: "La contraseña actual no es correcta.",
  validation_error: "Revise los datos del formulario.",
  invalid_category: "Elija una categoría válida.",
  invalid_responsible: "Elija como responsable a una persona de la iglesia.",
  invalid_assignee: "Elija como responsable a una persona de la iglesia.",
  invalid_person: "Elija una persona de la lista.",
  invalid_range: "La fecha de fin no puede ser anterior a la de inicio.",
  invalid_recurrence: "La repetición no es válida. Revise los datos.",
  too_many_occurrences: "Hay demasiados eventos en ese rango de fechas.",
  event_cancelled: "El evento está cancelado y ya no se puede modificar.",
  event_not_recurring: "Solo se puede cancelar una ocurrencia de un evento que se repite.",
  event_not_completed: "El evento no está marcado como realizado.",
  recurring_event_cannot_be_completed:
    "Un evento que se repite no se marca como realizado; cancele una ocurrencia o la serie.",
  occurrence_not_found: "Esa fecha no pertenece al evento.",
  occurrence_already_cancelled: "Esa ocurrencia ya estaba cancelada.",
  invalid_status_transition: "Ese cambio de estado no está permitido desde el estado actual.",
  internal_error: "Ocurrió un problema en el servidor. Intente de nuevo en unos minutos.",
};

const FALLBACK = "No fue posible completar la acción. Intente de nuevo en unos minutos.";

export function problemMessage(error: unknown): string {
  if (typeof error === "object" && error !== null) {
    const { code, detail } = error as { code?: unknown; detail?: unknown };
    if (typeof code === "string" && MESSAGES[code]) return MESSAGES[code];
    // El detalle de weak_password lo redacta el backend para mostrarlo tal cual.
    if (code === "weak_password" && typeof detail === "string") return detail;
  }
  return FALLBACK;
}

/** Acepta solo rutas internas ("/algo"): evita redirecciones abiertas con ?next=. */
export function safeNextPath(next: string | null | undefined): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) return "/";
  return next;
}
