import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

// Requieren datos reales creados con el CLI (docs/runbooks/desarrollo-local.md, «Datos para e2e»):
//   E2E_SECRETARY_EMAIL/PASSWORD  rol secretary        E2E_ADMIN_EMAIL/PASSWORD  rol church_admin
//   E2E_RESET_EMAIL/PASSWORD      rol secretary (su contraseña se restablece a sí misma: idempotente)
const env = (name: string) => process.env[name] ?? "";
const hasData = ["E2E_SECRETARY_EMAIL", "E2E_ADMIN_EMAIL", "E2E_RESET_EMAIL"].every((n) => env(n));
test.skip(!hasData, "Faltan variables E2E_* (ver docs/runbooks/desarrollo-local.md)");

// Next.js tiene su propio role="alert" (anunciador de rutas): se excluye para leer solo los avisos de la página.
const alertOf = (page: Page) => page.locator('[role="alert"]:not(#__next-route-announcer__)');

const baseURL = process.env.E2E_BASE_URL ?? "http://localhost:3000";

async function apiLogin(request: APIRequestContext, email: string, password: string) {
  const response = await request.post("/api/v1/auth/login", {
    data: { email, password },
    headers: { Origin: baseURL },
  });
  expect(response.status(), await response.text()).toBe(200);
  return (await response.json()) as { csrf_token: string; user: { id: string } };
}

async function uiLogin(page: Page, email: string, password: string) {
  await page.goto("/login");
  await page.getByLabel("Correo electrónico").fill(email);
  await page.getByLabel("Contraseña").fill(password);
  await page.getByRole("button", { name: "Ingresar" }).click();
}

test("una persona sin sesión que abre una página protegida va a /login", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("heading", { name: "Iniciar sesión" })).toBeVisible();
});

test("una cookie falsa no da acceso: la página redirige a /login", async ({ page, context }) => {
  await context.addCookies([{ name: "ipuc_session", value: "f".repeat(43), url: baseURL }]);
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
});

test("credenciales incorrectas muestran un error genérico y no inician sesión", async ({
  page,
}) => {
  // Correo aleatorio: el límite de intentos es por correo y no debe afectar a las demás pruebas.
  await uiLogin(
    page,
    `nadie-${Date.now()}-${Math.random().toString(36).slice(2)}@ejemplo.org`,
    "mala contraseña",
  );
  await expect(alertOf(page)).toHaveText("Correo o contraseña incorrectos.");
  await expect(page).toHaveURL(/\/login/);
});

test("la Secretaría inicia sesión, ve su iglesia y rol, y cierra sesión", async ({
  page,
  context,
}) => {
  await uiLogin(page, env("E2E_SECRETARY_EMAIL"), env("E2E_SECRETARY_PASSWORD"));
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByText("Secretaría", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /Cerrar sesión/ })).toBeVisible();
  // La tarjeta de estado del sistema (Fase 1) sigue funcionando para quien tiene sesión.
  await expect(page.getByText("Conectada")).toBeVisible();

  // Cookie de sesión: HttpOnly, SameSite=Lax, ilegible desde JavaScript. Nada en localStorage.
  const cookie = (await context.cookies()).find((c) => c.name.endsWith("ipuc_session"));
  expect(cookie).toBeDefined();
  expect(cookie).toMatchObject({ httpOnly: true, sameSite: "Lax", path: "/" });
  expect(await page.evaluate(() => document.cookie)).not.toContain("ipuc_session");
  expect(await page.evaluate(() => Object.keys(window.localStorage))).toEqual([]);
  expect(await page.evaluate(() => Object.keys(window.sessionStorage))).toEqual([]);

  await page.getByRole("button", { name: /Cerrar sesión/ }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
  expect((await page.request.get("/api/v1/auth/me")).status()).toBe(401);
});

test("el backend rechaza peticiones sin token CSRF o con un origen ajeno (sistema real)", async ({
  request,
}) => {
  const me = await apiLogin(request, env("E2E_SECRETARY_EMAIL"), env("E2E_SECRETARY_PASSWORD"));
  const noToken = await request.post("/api/v1/auth/logout", { headers: { Origin: baseURL } });
  expect(noToken.status()).toBe(403);
  const foreign = await request.post("/api/v1/auth/logout", {
    headers: { Origin: "https://evil.example", "X-CSRF-Token": me.csrf_token },
  });
  expect(foreign.status()).toBe(403);
  const ok = await request.post("/api/v1/auth/logout", {
    headers: { Origin: baseURL, "X-CSRF-Token": me.csrf_token },
  });
  expect(ok.status()).toBe(204);
});

test("la Secretaría no puede emitir enlaces de restablecimiento (solo church_admin)", async ({
  request,
}) => {
  const me = await apiLogin(request, env("E2E_SECRETARY_EMAIL"), env("E2E_SECRETARY_PASSWORD"));
  const response = await request.post(`/api/v1/users/${me.user.id}/password-reset`, {
    headers: { Origin: baseURL, "X-CSRF-Token": me.csrf_token },
  });
  expect(response.status()).toBe(403);
});

test("restablecimiento asistido: la administración emite un enlace y la persona cambia su contraseña", async ({
  page,
  request,
  playwright,
}) => {
  // 1) Quien administra obtiene el id de la persona (inicia sesión con su propio contexto) y emite el enlace.
  const target = await playwright.request.newContext({ baseURL });
  const targetMe = await apiLogin(target, env("E2E_RESET_EMAIL"), env("E2E_RESET_PASSWORD"));
  const admin = await apiLogin(request, env("E2E_ADMIN_EMAIL"), env("E2E_ADMIN_PASSWORD"));
  const issued = await request.post(`/api/v1/users/${targetMe.user.id}/password-reset`, {
    headers: { Origin: baseURL, "X-CSRF-Token": admin.csrf_token },
  });
  expect(issued.status(), await issued.text()).toBe(200);
  const { reset_path: resetPath } = (await issued.json()) as { reset_path: string };

  // 2) La persona abre el enlace: el token se retira de la barra de direcciones.
  await page.goto(resetPath);
  await expect(page.getByRole("heading", { name: "Restablecer contraseña" })).toBeVisible();
  await expect(page).toHaveURL(/\/restablecer-contrasena$/);

  const newPassword = env("E2E_RESET_PASSWORD"); // se vuelve a fijar la misma: la prueba es repetible
  await page.getByLabel("Nueva contraseña").fill(newPassword);
  await page.getByLabel("Repita la contraseña").fill(newPassword);
  await page.getByRole("button", { name: "Guardar contraseña" }).click();
  await expect(page.getByText(/Su contraseña fue cambiada/)).toBeVisible();

  // 3) El enlace era de un solo uso y la sesión anterior quedó revocada.
  expect((await target.get("/api/v1/auth/me")).status()).toBe(401);
  const replay = await request.post("/api/v1/auth/password/reset", {
    data: { token: resetPath.split("token=")[1], new_password: newPassword },
    headers: { Origin: baseURL },
  });
  expect(replay.status()).toBe(400);

  // 4) Puede iniciar sesión con la contraseña nueva.
  await page.getByRole("link", { name: "Ir a iniciar sesión" }).click();
  await uiLogin(page, env("E2E_RESET_EMAIL"), newPassword);
  await expect(page).toHaveURL(/\/$/);
  await target.dispose();
});

test("un enlace de restablecimiento inventado no sirve", async ({ page }) => {
  await page.goto(`/restablecer-contrasena?token=${"x".repeat(43)}`);
  await page.getByLabel("Nueva contraseña").fill("una contraseña muy larga");
  await page.getByLabel("Repita la contraseña").fill("una contraseña muy larga");
  await page.getByRole("button", { name: "Guardar contraseña" }).click();
  await expect(alertOf(page)).toContainText("ya fue usado");
});

test("el login es usable en móvil sin desbordes", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 700 });
  await page.goto("/login");
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  expect(overflow).toBe(false);
});

test("cabeceras de seguridad de la página y flujo de acceso sin violaciones de CSP", async ({
  page,
}) => {
  const violations: string[] = [];
  page.on("console", (m) => {
    if (m.text().includes("Content Security Policy")) violations.push(m.text());
  });
  const response = await page.goto("/login");
  const headers = response!.headers();
  expect(headers["x-content-type-options"]).toBe("nosniff");
  expect(headers["x-frame-options"]).toBe("DENY");
  expect(headers["referrer-policy"]).toBeTruthy();
  // CSP y HSTS solo se envían en compilaciones de producción (como el servidor e2e).
  expect(headers["content-security-policy"]).toContain("frame-ancestors 'none'");
  expect(headers["content-security-policy"]).toContain("default-src 'self'");
  expect(headers["strict-transport-security"]).toContain("max-age=");

  await uiLogin(page, env("E2E_SECRETARY_EMAIL"), env("E2E_SECRETARY_PASSWORD"));
  await expect(page.getByText("Conectada")).toBeVisible();
  expect(violations).toEqual([]);
});
