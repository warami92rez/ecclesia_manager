import AxeBuilder from "@axe-core/playwright";

import { expect, test, type Page } from "@playwright/test";

import { loginAs, requireE2EData, uiLogin } from "./helpers";

// Fase 6: reuniones y actas, acuerdos → tarea, y configuración (iglesia, personas, categorías, avisos).
requireE2EData("ADMIN", "SECRETARY", "VIEWER");

test.describe.configure({ mode: "serial" });
test.skip(({ isMobile }) => isMobile, "las pruebas que crean datos corren solo en escritorio");

const TZ = "America/Bogota";
const RUN = Date.now().toString(36);

function dayOffset(offsetDays: number): string {
  const base = new Date(Date.now() + offsetDays * 86_400_000);
  return new Intl.DateTimeFormat("en-CA", { timeZone: TZ }).format(base);
}

async function expectNoAxeViolations(page: Page) {
  await expect(page.locator("[data-sonner-toast]")).toHaveCount(0, { timeout: 15_000 });
  await expect(page.getByRole("dialog")).toHaveCount(0);
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .exclude("#__next-route-announcer__")
    .analyze();
  expect(
    results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`),
  ).toEqual([]);
}

const MEETING = `Junta directiva ${RUN}`;
const AGREEMENT = `Cotizar el techo ${RUN}`;
const CATEGORY = `Aseo ${RUN}`;
const GUEST_EMAIL = `invitada.${RUN}@ejemplo.org`;
const GUEST_NAME = `Invitada ${RUN}`;

test("acta: borrador → acuerdo → tarea → aprobación bloquea la edición → reabrir", async ({
  page,
}) => {
  await loginAs(page, "SECRETARY");
  await page.goto("/reuniones");
  await expect(page.getByRole("heading", { level: 1, name: "Reuniones y actas" })).toBeVisible();

  await page.getByRole("button", { name: "Nueva acta" }).first().click();
  const form = page.getByRole("dialog", { name: "Nueva acta" });
  await form.getByRole("button", { name: "Crear acta" }).click();
  await expect(form.getByText("Escriba el título.")).toBeVisible();
  await form.getByLabel("Título").fill(MEETING);
  await form.getByLabel("Fecha y hora de la reunión").fill(`${dayOffset(0)}T10:00`);
  await form.getByLabel("Otros asistentes").fill("Visitante uno\nVisitante dos");
  await form.getByLabel("Decisiones").fill("Se aprobó cambiar el techo.");
  await form.getByRole("button", { name: "Crear acta" }).click();
  await expect(page.getByText("Acta creada como borrador.")).toBeVisible();

  const detail = page.getByRole("dialog");
  await expect(detail.getByRole("heading", { name: MEETING })).toBeVisible();
  await expect(detail.getByText("Borrador").first()).toBeVisible();
  await expect(detail.getByText(/Visitante uno/)).toBeVisible();

  // Un acuerdo con fecha límite.
  await detail.getByRole("button", { name: "Agregar acuerdo" }).click();
  const agreement = page.getByRole("dialog", { name: "Nuevo acuerdo" });
  await agreement.getByRole("textbox", { name: "Acuerdo", exact: true }).fill(AGREEMENT);
  await agreement.getByLabel("Fecha límite").fill(dayOffset(10));
  await agreement.getByRole("button", { name: "Registrar acuerdo" }).click();
  await expect(page.getByText("Acuerdo registrado.")).toBeVisible();
  await page.getByRole("button", { name: AGREEMENT }).click();

  // Seguimiento + conversión idempotente en tarea.
  const agr = page.getByRole("dialog", { name: "Acuerdo" });
  await agr.getByRole("textbox", { name: "Novedad" }).fill("Se pidieron dos cotizaciones.");
  await agr.getByLabel("Cambiar el estado").selectOption({ label: "En curso" });
  await agr.getByRole("button", { name: "Registrar seguimiento" }).click();
  await expect(page.getByText("Seguimiento registrado.")).toBeVisible();
  await expect(agr.getByText("Se pidieron dos cotizaciones.")).toBeVisible();

  await agr.getByRole("button", { name: "Convertir en tarea" }).click();
  await agr.getByLabel("Categoría de la tarea").selectOption({ index: 1 });
  await agr.getByRole("button", { name: "Crear la tarea" }).click();
  await expect(
    page.locator("[data-sonner-toast]").filter({ hasText: /Se creó la tarea/ }),
  ).toBeVisible();
  await expect(agr.getByRole("link", { name: new RegExp(AGREEMENT) })).toBeVisible();
  await expect(agr.getByRole("button", { name: "Convertir en tarea" })).toHaveCount(0);

  // La tarea existe y muestra de qué acuerdo viene.
  await page.goto("/tareas");
  await page.getByRole("searchbox", { name: "Buscar" }).fill(AGREEMENT);
  await expect(page.getByRole("row", { name: new RegExp(AGREEMENT) })).toContainText("Acuerdo:");

  // Aprobar: la edición desaparece; reabrir la devuelve.
  await page.goto("/reuniones");
  await page.getByRole("button", { name: MEETING }).click();
  const meeting = page.getByRole("dialog", { name: "Acta de reunión" });
  await meeting.getByRole("button", { name: "Aprobar acta" }).click();
  await page
    .getByRole("dialog", { name: "¿Aprobar esta acta?" })
    .getByRole("button", { name: "Aprobar acta" })
    .click();
  await expect(page.getByText("Acta aprobada.")).toBeVisible();
  await expect(meeting.getByText(/Acta aprobada/).first()).toBeVisible();
  await expect(meeting.getByRole("button", { name: "Editar acta" })).toHaveCount(0);
  await meeting.getByRole("button", { name: "Reabrir para corregir" }).click();
  await page
    .getByRole("dialog", { name: "¿Reabrir esta acta?" })
    .getByRole("button", { name: "Reabrir acta" })
    .click();
  await expect(page.getByText("Acta reabierta.")).toBeVisible();
  await expect(meeting.getByRole("button", { name: "Editar acta" })).toBeVisible();
  await page.keyboard.press("Escape");

  await page.getByRole("tab", { name: "Acuerdos" }).click();
  await expect(page.getByRole("row", { name: new RegExp(AGREEMENT) })).toContainText("En curso");
  await expectNoAxeViolations(page);
});

test("consulta: quien solo lee ve las actas pero no puede crear ni aprobar", async ({ page }) => {
  await loginAs(page, "VIEWER");
  await page.goto("/reuniones");
  await expect(page.getByRole("row", { name: new RegExp(MEETING) })).toBeVisible();
  await expect(page.getByRole("button", { name: "Nueva acta" })).toHaveCount(0);
  await page.getByRole("button", { name: MEETING }).click();
  const meeting = page.getByRole("dialog", { name: "Acta de reunión" });
  await expect(meeting.getByRole("button", { name: /Aprobar|Editar|Agregar/ })).toHaveCount(0);
});

test("configuración: la secretaría solo ve «Mis avisos» y puede silenciar un tipo", async ({
  page,
}) => {
  await loginAs(page, "SECRETARY");
  await page.goto("/configuracion");
  await expect(page.getByRole("tab")).toHaveCount(1);
  const box = page.getByRole("checkbox", { name: "Tareas por vencer" });
  if (!(await box.isChecked())) {
    await box.click(); // deja el punto de partida conocido si una corrida anterior quedó a medias
    await expect(box).toBeChecked();
  }
  await box.click(); // el estado llega del servidor: no se marca de inmediato
  await expect(box).not.toBeChecked();
  await page.reload();
  await expect(page.getByRole("checkbox", { name: "Tareas por vencer" })).not.toBeChecked();
  await page.getByRole("checkbox", { name: "Tareas por vencer" }).click(); // se deja como estaba
  await expect(page.getByRole("checkbox", { name: "Tareas por vencer" })).toBeChecked();
});

test("configuración: la administración edita la iglesia, las categorías e invita a una persona", async ({
  page,
  browser,
}) => {
  await loginAs(page, "ADMIN");
  await page.goto("/configuracion");
  await expect(page.getByRole("tab")).toHaveCount(4);

  // Iglesia: validación y guardado (se deja el valor original).
  await page.getByRole("tab", { name: "Iglesia" }).click();
  const offsets = page.getByLabel("Días de anticipación de vencimientos");
  const original = await offsets.inputValue();
  await offsets.fill("3, 3");
  await page.getByRole("button", { name: "Guardar cambios" }).click();
  await expect(page.getByText("No repita días.")).toBeVisible();
  await offsets.fill("7, 2, 0");
  await page.getByRole("button", { name: "Guardar cambios" }).click();
  await expect(page.getByText("Datos de la iglesia guardados.")).toBeVisible();
  await offsets.fill(original);
  await page.getByRole("button", { name: "Guardar cambios" }).click();
  await expect(page.getByText("Datos de la iglesia guardados.")).toBeVisible();

  // Categorías: crear y archivar.
  await page.getByRole("tab", { name: "Categorías" }).click();
  await page.getByRole("button", { name: "Nueva categoría" }).click();
  const cat = page.getByRole("dialog", { name: "Nueva categoría" });
  await cat.getByLabel("Color").fill("rojo");
  await cat.getByLabel("Nombre").fill(CATEGORY);
  await cat.getByRole("button", { name: "Crear categoría" }).click();
  await expect(cat.getByText("Use el formato #RRGGBB.")).toBeVisible();
  await cat.getByLabel("Color").fill("#126a40");
  await cat.getByRole("button", { name: "Crear categoría" }).click();
  await expect(page.getByText("Categoría creada.")).toBeVisible();
  await expect(page.getByRole("row", { name: new RegExp(CATEGORY) })).toContainText("En uso");
  await page.getByRole("button", { name: `Archivar ${CATEGORY}` }).click();
  await expect(page.getByRole("row", { name: new RegExp(CATEGORY) })).toContainText("Archivada");

  // Personas: la invitación entrega un enlace que sirve una sola vez.
  await page.getByRole("tab", { name: "Personas" }).click();
  await page.getByRole("button", { name: "Invitar persona" }).click();
  const invite = page.getByRole("dialog", { name: "Invitar persona" });
  await invite.getByRole("button", { name: "Crear acceso" }).click();
  await expect(invite.getByText("Escriba el nombre.")).toBeVisible();
  await invite.getByLabel("Nombre completo").fill(GUEST_NAME);
  await invite.getByLabel("Correo").fill(GUEST_EMAIL);
  await invite.getByLabel("Rol").selectOption("viewer");
  await invite.getByRole("button", { name: "Crear acceso" }).click();
  const linkDialog = page.getByRole("dialog", { name: "Enlace de un solo uso" });
  const url = await linkDialog.getByLabel("Enlace").inputValue();
  expect(url).toContain("/restablecer-contrasena?token=");
  await linkDialog.getByRole("button", { name: "Listo" }).click();
  await expect(page.getByRole("row", { name: new RegExp(GUEST_NAME) })).toContainText("Con acceso");

  // La persona abre el enlace, elige su contraseña e ingresa; el enlace no se reutiliza.
  const guest = await browser.newContext();
  const guestPage = await guest.newPage();
  await guestPage.goto(url);
  const password = `clave-${RUN}-larga-y-segura`;
  await guestPage.getByLabel("Nueva contraseña").fill(password);
  await guestPage.getByLabel("Repita la contraseña").fill(password);
  await guestPage.getByRole("button", { name: "Guardar contraseña" }).click();
  await expect(guestPage.getByText(/Su contraseña fue cambiada/)).toBeVisible();
  await uiLogin(guestPage, GUEST_EMAIL, password);
  await expect(guestPage).toHaveURL(/\/$/);
  await guestPage.goto(url);
  await guestPage.getByLabel("Nueva contraseña").fill(password);
  await guestPage.getByLabel("Repita la contraseña").fill(password);
  await guestPage.getByRole("button", { name: "Guardar contraseña" }).click();
  await expect(guestPage.getByRole("alert").filter({ hasText: "ya fue usado" })).toBeVisible();
  await guest.close();

  // Quitar el acceso pide confirmación y no se puede uno quitárselo a sí mismo.
  await expect(page.getByRole("button", { name: /Quitar acceso a .*\(usted\)/ })).toHaveCount(0);
  await page.getByRole("button", { name: `Quitar acceso a ${GUEST_NAME}` }).click();
  await page
    .getByRole("dialog", { name: "¿Quitar el acceso?" })
    .getByRole("button", { name: "Quitar acceso" })
    .click();
  await expect(page.getByText("Acceso retirado.")).toBeVisible();
  await expect(page.getByRole("row", { name: new RegExp(GUEST_NAME) })).toContainText("Sin acceso");
  await expectNoAxeViolations(page);
});

test("inicio: la administración ve la actividad reciente, sin datos pastorales ni lecturas", async ({
  page,
}) => {
  await loginAs(page, "ADMIN");
  const widget = page.getByRole("region", { name: "Actividad reciente" });
  await expect(widget).toBeVisible();
  await expect(widget.getByRole("listitem").first()).toBeVisible();
  await expect(widget).not.toContainText(/pastoral|familia/i);
  await expectNoAxeViolations(page);
});
