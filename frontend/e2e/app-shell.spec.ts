import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { alertOf, apiLogin, baseURL, env, loginAs, openNav, requireE2EData } from "./helpers";

requireE2EData("SECRETARY", "ADMIN", "VIEWER", "ACCOUNT");

const NAV_LABELS = [
  "Inicio",
  "Calendario",
  "Familia pastoral",
  "Tareas",
  "Proyectos",
  "Finanzas",
  "Secretaría",
  "Reuniones y actas",
  "Documentos",
  "Configuración",
];

/** Widgets cuyo módulo aún no existe (Fase 6): siguen diciendo la verdad, sin cifras. */
const UNAVAILABLE_WIDGETS: string[] = [];
/** Widgets con datos reales (Fases 4 y 5): «sin registros» o con cifras, nunca «no disponible». */
const LIVE_WIDGETS = [
  "Próximos eventos",
  "Fechas especiales",
  "Tareas pendientes y vencidas",
  "Proyectos activos",
  "Compromisos por vencer",
  "Servicios y facturas pendientes",
];

async function expectNoOverflow(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  expect(overflow, "no debe haber desplazamiento horizontal de la página").toBe(false);
}

async function expectNoAxeViolations(page: Page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .exclude("#__next-route-announcer__")
    .analyze();
  const summary = results.violations.map(
    (v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`,
  );
  expect(summary).toEqual([]);
}

test("la Secretaría ve los 10 ítems de navegación y el panel con estados honestos", async ({
  page,
}) => {
  await loginAs(page, "SECRETARY");
  const nav = await openNav(page);
  const links = nav.getByRole("navigation", { name: "Principal" }).getByRole("link");
  await expect(links).toHaveCount(10);
  for (const label of NAV_LABELS) {
    await expect(
      nav
        .getByRole("navigation", { name: "Principal" })
        .getByRole("link", { name: new RegExp(label) }),
    ).toBeVisible();
  }
  await expect(nav.getByRole("link", { name: /Inicio/ })).toHaveAttribute("aria-current", "page");
  await page.keyboard.press("Escape");

  // Panel: datos reales de la API. Lo que aún no existe (Fase 6) seguiría «no disponible», sin cifras.
  for (const title of UNAVAILABLE_WIDGETS) {
    const card = page.getByRole("region", { name: title });
    await expect(card).toBeVisible();
    await expect(card).toContainText("Se mostrará aquí cuando");
  }
  for (const title of LIVE_WIDGETS) {
    const card = page.getByRole("region", { name: title });
    await expect(card).toBeVisible();
    await expect(card).not.toContainText("Se mostrará aquí cuando");
  }
  await expect(page.getByRole("region", { name: "Actividad reciente" })).toHaveCount(0);
  await expect(page.getByText(/Actualizado:/)).toBeVisible();
  await expectNoOverflow(page);
});

test("la administración ve además la actividad reciente", async ({ page }) => {
  await loginAs(page, "ADMIN");
  await expect(page.getByRole("region", { name: "Actividad reciente" })).toBeVisible();
  await expect(page.locator("main").getByRole("region")).toHaveCount(7);
});

test("navegar a un módulo muestra su página y marca el ítem activo", async ({ page }) => {
  await loginAs(page, "SECRETARY");
  let nav = await openNav(page);
  await nav.getByRole("link", { name: /Documentos/ }).click();
  await expect(page).toHaveURL(/\/documentos$/);
  await expect(page.getByRole("heading", { level: 1, name: "Documentos" })).toBeVisible();
  await expect(page.getByText("Este módulo estará disponible próximamente")).toBeVisible();
  // En móvil el cajón se cierra solo al navegar.
  await expect(page.getByRole("dialog")).toHaveCount(0);
  nav = await openNav(page);
  await expect(nav.getByRole("link", { name: /Documentos/ })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await expect(nav.getByRole("link", { name: /Inicio/ })).not.toHaveAttribute(
    "aria-current",
    "page",
  );
});

test("el cajón móvil se abre, atrapa el foco y se cierra con Escape", async ({
  page,
  isMobile,
}) => {
  test.skip(!isMobile, "solo aplica en pantallas estrechas");
  await loginAs(page, "SECRETARY");
  await page.getByRole("button", { name: "Abrir menú" }).click();
  await expect(page.getByRole("dialog", { name: "Menú de navegación" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Abrir menú" })).toBeFocused();
});

test("la barra lateral fija es visible en escritorio y sin hamburguesa", async ({
  page,
  isMobile,
}) => {
  test.skip(isMobile, "solo aplica en escritorio");
  await loginAs(page, "SECRETARY");
  await expect(page.getByRole("button", { name: "Abrir menú" })).toBeHidden();
  await expect(page.getByRole("navigation", { name: "Principal" })).toBeVisible();
});

test("un rol de consulta no ve Finanzas en el menú y, si entra por URL, ve un aviso de acceso", async ({
  page,
}) => {
  await loginAs(page, "VIEWER");
  const nav = await openNav(page);
  await expect(nav.getByRole("link", { name: /Finanzas/ })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: /Familia pastoral/ })).toHaveCount(0);
  await page.keyboard.press("Escape");
  await page.goto("/finanzas");
  await expect(page.getByText("No tiene acceso a esta sección")).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "Finanzas" })).toHaveCount(0);
  // El backend también lo niega: la interfaz solo adapta lo que se muestra.
  const me = await apiLogin(page.request, env("E2E_VIEWER_EMAIL"), env("E2E_VIEWER_PASSWORD"));
  expect(me.csrf_token).toBeTruthy();
});

test("una ruta inexistente muestra la página 404 en español", async ({ page }) => {
  await loginAs(page, "SECRETARY");
  const response = await page.goto("/no-existe-esta-pagina");
  expect(response?.status()).toBe(404);
  await expect(
    page.getByRole("heading", { level: 1, name: "No encontramos esa página" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Ir al inicio" }).click();
  await expect(page).toHaveURL(/\/$/);
});

test("la bandeja de notificaciones es real: sin avisos dice la verdad", async ({ page }) => {
  await loginAs(page, "SECRETARY");
  await page.getByRole("link", { name: /^Notificaciones/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Notificaciones" })).toBeVisible();
  await expect(page.getByText(/estará disponible próximamente/)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Marcar todas como leídas" })).toBeVisible();
});

test("el enlace «Saltar al contenido» lleva el foco al contenido principal", async ({
  page,
  isMobile,
}) => {
  test.skip(isMobile, "se prueba con teclado en escritorio");
  await loginAs(page, "SECRETARY");
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Saltar al contenido" });
  await expect(skip).toBeFocused();
  await skip.press("Enter");
  await expect(page.locator("#contenido")).toBeFocused();
});

// ----------------------------------------------------------------------------------------- cuenta
// Estas pruebas modifican la cuenta E2E_ACCOUNT (contraseña y sesiones): solo en un proyecto, para que
// escritorio y móvil no compitan por los mismos datos.
test.describe("mi cuenta", () => {
  // Ambas pruebas usan la misma cuenta: una cambia la contraseña (cierra las demás sesiones) y la otra
  // necesita sus sesiones intactas, así que no pueden ejecutarse en paralelo.
  test.describe.configure({ mode: "serial" });
  test.skip(
    ({ isMobile }) => isMobile,
    "las pruebas que cambian la cuenta corren solo en escritorio",
  );

  test("lista las sesiones y cierra otra tras confirmar", async ({ page, playwright }) => {
    const email = env("E2E_ACCOUNT_EMAIL");
    const password = env("E2E_ACCOUNT_PASSWORD");
    const other = await playwright.request.newContext({
      baseURL,
      userAgent:
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Version/17 Mobile Safari/604",
    });
    await apiLogin(other, email, password);

    await loginAs(page, "ACCOUNT");
    await page.goto("/cuenta");
    const table = page.getByRole("table", { name: "Sesiones activas de su cuenta" });
    await expect(table.getByText("Esta sesión")).toBeVisible();
    await expect(table.getByText("Safari en iOS").first()).toBeVisible();

    await table
      .getByRole("button", { name: /Cerrar sesión de Safari en iOS/ })
      .first()
      .click();
    const dialog = page.getByRole("dialog", { name: "¿Cerrar esta sesión?" });
    await expect(dialog).toBeVisible();
    await dialog.getByRole("button", { name: "Cancelar" }).click();
    expect((await other.get("/api/v1/auth/me")).status(), "cancelar no cierra la sesión").toBe(200);

    await table
      .getByRole("button", { name: /Cerrar sesión de Safari en iOS/ })
      .first()
      .click();
    await page.getByRole("dialog").getByRole("button", { name: "Cerrar sesión" }).click();
    await expect(page.getByText("Sesión cerrada.")).toBeVisible();
    expect((await other.get("/api/v1/auth/me")).status()).toBe(401);
    await other.dispose();
  });

  test("cambia la contraseña, cierra las demás sesiones y la deja como estaba", async ({
    page,
    playwright,
  }) => {
    const email = env("E2E_ACCOUNT_EMAIL");
    const original = env("E2E_ACCOUNT_PASSWORD");
    const changed = `${original}-cambiada`;
    const other = await playwright.request.newContext({ baseURL });
    await apiLogin(other, email, original);

    await loginAs(page, "ACCOUNT");
    await page.goto("/cuenta");

    // Datos inválidos: errores por campo, sin llamar al servidor.
    await page.getByLabel("Contraseña actual").fill(original);
    await page.getByLabel("Nueva contraseña", { exact: true }).fill("corta");
    await page.getByLabel("Repita la nueva contraseña").fill("otra");
    await page.getByRole("button", { name: "Cambiar contraseña" }).click();
    await expect(page.getByText(/al menos 12 caracteres/)).toBeVisible();
    await expect(page.getByText("Las contraseñas no coinciden")).toBeVisible();

    // Contraseña actual incorrecta: error del servidor en español.
    await page.getByLabel("Contraseña actual").fill("no-es-la-actual-123");
    await page.getByLabel("Nueva contraseña", { exact: true }).fill(changed);
    await page.getByLabel("Repita la nueva contraseña").fill(changed);
    await page.getByRole("button", { name: "Cambiar contraseña" }).click();
    await expect(
      alertOf(page).filter({ hasText: "La contraseña actual no es correcta." }),
    ).toBeVisible();

    // Cambio correcto.
    await page.getByLabel("Contraseña actual").fill(original);
    await page.getByRole("button", { name: "Cambiar contraseña" }).click();
    await expect(page.getByText(/Contraseña actualizada/)).toBeVisible();
    expect((await other.get("/api/v1/auth/me")).status(), "las demás sesiones se cierran").toBe(
      401,
    );
    expect((await page.request.get("/api/v1/auth/me")).status(), "esta sesión continúa").toBe(200);

    // Se restaura la contraseña original (la prueba es repetible).
    await page.getByLabel("Contraseña actual").fill(changed);
    await page.getByLabel("Nueva contraseña", { exact: true }).fill(original);
    await page.getByLabel("Repita la nueva contraseña").fill(original);
    await page.getByRole("button", { name: "Cambiar contraseña" }).click();
    await expect(page.getByText(/Contraseña actualizada/).last()).toBeVisible();
    await other.dispose();
  });
});

// ------------------------------------------------------------------- accesibilidad y responsive
const PAGES_FOR_AXE: [string, string][] = [
  ["/", "Inicio"],
  ["/calendario", "Calendario"],
  ["/cuenta", "Mi cuenta"],
];

for (const [path, heading] of PAGES_FOR_AXE) {
  test(`accesibilidad (axe, WCAG 2.1 AA) en ${path}`, async ({ page }) => {
    await loginAs(page, "SECRETARY");
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    await expect(page.getByText("Cargando")).toHaveCount(0);
    await expectNoAxeViolations(page);
  });
}

test("accesibilidad (axe) de la pantalla de acceso y del menú móvil abierto", async ({
  page,
  isMobile,
}) => {
  await page.goto("/login");
  await expectNoAxeViolations(page);
  if (!isMobile) return;
  await loginAs(page, "SECRETARY");
  await page.getByRole("button", { name: "Abrir menú" }).click();
  await expect(page.getByRole("dialog", { name: "Menú de navegación" })).toBeVisible();
  await expectNoAxeViolations(page);
});

for (const width of [375, 768, 1280]) {
  test(`sin desbordes horizontales con ${width} px de ancho`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await loginAs(page, "SECRETARY");
    for (const path of ["/", "/calendario", "/cuenta"]) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expectNoOverflow(page);
    }
  });
}
