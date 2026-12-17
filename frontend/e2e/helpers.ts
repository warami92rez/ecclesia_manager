import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

// Requieren datos reales creados con el CLI (docs/runbooks/desarrollo-local.md, «Datos para e2e»):
//   E2E_ADMIN_*      rol church_admin        E2E_SECRETARY_*  rol secretary
//   E2E_VIEWER_*     rol viewer              E2E_RESET_*      rol secretary (su contraseña se restablece a sí misma)
//   E2E_ACCOUNT_*    rol secretary (pruebas que cambian contraseña y cierran sesiones; no se comparte)
export const env = (name: string) => process.env[name] ?? "";
export const baseURL = process.env.E2E_BASE_URL ?? "http://localhost:3000";

export function requireE2EData(...prefixes: string[]) {
  const missing = prefixes.filter((p) => !env(`E2E_${p}_EMAIL`) || !env(`E2E_${p}_PASSWORD`));
  test.skip(missing.length > 0, "Faltan variables E2E_* (ver docs/runbooks/desarrollo-local.md)");
}

// Next.js tiene su propio role="alert" (anunciador de rutas): se excluye para leer solo los avisos de la página.
export const alertOf = (page: Page) =>
  page.locator('[role="alert"]:not(#__next-route-announcer__)');

export async function apiLogin(request: APIRequestContext, email: string, password: string) {
  const response = await request.post("/api/v1/auth/login", {
    data: { email, password },
    headers: { Origin: baseURL },
  });
  expect(response.status(), await response.text()).toBe(200);
  return (await response.json()) as { csrf_token: string; user: { id: string } };
}

export async function uiLogin(page: Page, email: string, password: string) {
  await page.goto("/login");
  await page.getByLabel("Correo electrónico").fill(email);
  await page.getByLabel("Contraseña").fill(password);
  await page.getByRole("button", { name: "Ingresar" }).click();
}

export const loginAs = async (page: Page, who: "ADMIN" | "SECRETARY" | "VIEWER" | "ACCOUNT") => {
  await uiLogin(page, env(`E2E_${who}_EMAIL`), env(`E2E_${who}_PASSWORD`));
  await expect(page).toHaveURL(/\/$/);
};

/** El menú lateral está siempre en el DOM en escritorio; en móvil se abre con el botón de hamburguesa. */
export async function openNav(page: Page) {
  const burger = page.getByRole("button", { name: "Abrir menú" });
  if (await burger.isVisible()) {
    await burger.click();
    return page.getByRole("dialog", { name: "Menú de navegación" });
  }
  return page;
}
