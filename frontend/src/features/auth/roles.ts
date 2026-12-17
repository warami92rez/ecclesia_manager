export const ROLE_LABELS: Record<string, string> = {
  church_admin: "Administración de la iglesia",
  secretary: "Secretaría",
  pastor: "Pastor",
  treasurer: "Tesorería",
  deacon: "Diácono",
  viewer: "Consulta",
};

export const roleLabel = (role: string | null | undefined): string =>
  (role && ROLE_LABELS[role]) || "Sin rol";
