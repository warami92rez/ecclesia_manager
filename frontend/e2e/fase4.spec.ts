import AxeBuilder from "@axe-core/playwright";
import { execSync } from "node:child_process";

import { expect, test, type Page } from "@playwright/test";

import { env, loginAs, requireE2EData } from "./helpers";

// Fase 4: calendario, recurrencia, avisos, tareas (lista y tablero) y familia pastoral, contra el sistema real.
// Los avisos necesitan una pasada del worker: E2E_WORKER_CMD (ver docs/runbooks/desarrollo-local.md). Además, la
// iglesia de prueba debe tener `reminder_time = '00:00'` para que el aviso de «1 día antes» ya esté vencido.
requireE2EData("SECRETARY", "VIEWER");

// Estas pruebas crean datos y comparten la iglesia de prueba: solo en escritorio y en serie.
test.describe.configure({ mode: "serial" });
test.skip(({ isMobile }) => isMobile, "las pruebas que crean datos corren solo en escritorio");

const TZ = "America/Bogota";
const RUN = Date.now().toString(36);

/** Fecha `YYYY-MM-DD` en la zona de la iglesia, desplazada `offsetDays` días respecto de hoy. */
function dayOffset(offsetDays: number): string {
  const base = new Date(Date.now() + offsetDays * 86_400_000);
  return new Intl.DateTimeFormat("en-CA", { timeZone: TZ }).format(base);
}

async function expectNoAxeViolations(page: Page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .exclude("#__next-route-announcer__")
    .analyze();
  expect(
    results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`),
  ).toEqual([]);
}

async function openAgenda(page: Page) {
  await page.getByRole("button", { name: "Agenda" }).click();
}

async function createEvent(
  page: Page,
  opts: {
    title: string;
    date: string;
    repeat?: "weekly";
    count?: string;
    reminderDayBefore?: boolean;
  },
) {
  await page.getByRole("button", { name: "Nuevo evento" }).click();
  const form = page.getByRole("dialog");
  await form.getByLabel("Título").fill(opts.title);
  await form.getByLabel("Categoría").selectOption({ index: 1 });
  await form.getByLabel("Fecha de inicio").fill(opts.date);
  await form.getByLabel("Hora de inicio").fill("10:00");
  await form.getByLabel("Hora de fin").fill("12:00");
  if (opts.repeat) {
    await form.getByLabel("Se repite").selectOption(opts.repeat);
    await form.getByLabel("Termina").selectOption("count");
    await form.getByLabel("Número de veces").fill(opts.count ?? "4");
  }
  if (opts.reminderDayBefore) await form.getByLabel("1 día antes").check();
  await form.getByRole("button", { name: "Crear evento" }).click();
  await expect(page.getByText("Evento creado.")).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}

test("crear un evento, verlo en el calendario y marcarlo como realizado", async ({ page }) => {
  await loginAs(page, "SECRETARY");
  await page.goto("/calendario");
  await expect(page.getByRole("heading", { level: 1, name: "Calendario" })).toBeVisible();
  const title = `Culto de prueba ${RUN}`;
  await createEvent(page, { title, date: dayOffset(0) });

  await openAgenda(page);
  const row = page.getByRole("button", { name: new RegExp(title) });
  await expect(row).toBeVisible();
  await row.click();
  const detail = page.getByRole("dialog", { name: title });
  await expect(detail.getByText("Programado")).toBeVisible();
  await expect(detail.getByText("No se repite")).toBeVisible();
  await detail.getByRole("button", { name: "Marcar como realizado" }).click();
  await expect(page.getByText("Evento marcado como realizado.")).toBeVisible();

  await page.getByRole("button", { name: new RegExp(title) }).click();
  await expect(page.getByRole("dialog", { name: title }).getByText("Realizado")).toBeVisible();
  await page.keyboard.press("Escape");
});

test("un evento semanal se expande en el backend y se puede cancelar una sola fecha", async ({
  page,
}) => {
  await loginAs(page, "SECRETARY");
  await page.goto("/calendario");
  const title = `Reunión semanal ${RUN}`;
  await createEvent(page, { title, date: dayOffset(0), repeat: "weekly", count: "4" });
  await openAgenda(page);
  const rows = page.getByRole("button", { name: new RegExp(title) });
  const before = await rows.count();
  expect(before).toBeGreaterThanOrEqual(1);

  await rows.first().click();
  const detail = page.getByRole("dialog", { name: title });
  await expect(detail.getByText(/Cada semana/)).toBeVisible();
  await detail.getByRole("button", { name: "Cancelar solo esta fecha" }).click();
  await page
    .getByRole("dialog", { name: "¿Cancelar solo esta fecha?" })
    .getByRole("button", { name: "Cancelar esta fecha" })
    .click();
  await expect(page.getByText("Se canceló esa fecha.")).toBeVisible();
  await expect(rows).toHaveCount(before - 1);
});

test("el aviso de «1 día antes» llega a la bandeja tras la pasada del worker y se marca como leído", async ({
  page,
}) => {
  test.skip(!env("E2E_WORKER_CMD"), "Falta E2E_WORKER_CMD (una pasada del worker)");
  await loginAs(page, "SECRETARY");
  await page.goto("/calendario");
  const title = `Vigilia ${RUN}`;
  await createEvent(page, { title, date: dayOffset(1), reminderDayBefore: true });

  execSync(env("E2E_WORKER_CMD"), { stdio: "pipe", shell: "/bin/bash" });
  // Idempotencia: una segunda pasada no duplica el aviso.
  execSync(env("E2E_WORKER_CMD"), { stdio: "pipe", shell: "/bin/bash" });

  await page.goto("/notificaciones");
  const notice = page.getByRole("link", { name: new RegExp(`Recordatorio mañana: ${title}`) });
  await expect(notice).toHaveCount(1);
  await expect(page.getByRole("link", { name: /Notificaciones: \d+ sin leer/ })).toBeVisible();
  await page
    .getByRole("button", { name: new RegExp(`Marcar como leída: Recordatorio mañana: ${title}`) })
    .click();
  await expect(
    page.getByRole("button", {
      name: new RegExp(`Marcar como leída: Recordatorio mañana: ${title}`),
    }),
  ).toHaveCount(0);
  await notice.click();
  await expect(page).toHaveURL(/\/calendario$/);
});

test("tareas: crear, filtrar, cambiar de estado en la lista y en el tablero (arrastre y selector)", async ({
  page,
}) => {
  await loginAs(page, "SECRETARY");
  await page.goto("/tareas");
  await expect(page.getByRole("heading", { level: 1, name: "Tareas" })).toBeVisible();
  const title = `Limpiar el templo ${RUN}`;

  await page.getByRole("button", { name: "Nueva tarea" }).click();
  const form = page.getByRole("dialog", { name: "Nueva tarea" });
  await form.getByRole("button", { name: "Crear tarea" }).click();
  await expect(form.getByText("Escriba el título.")).toBeVisible(); // validación en el cliente
  await form.getByLabel("Título").fill(title);
  await form.getByLabel("Categoría").selectOption({ index: 1 });
  await form.getByLabel("Prioridad").selectOption("high");
  await form.getByLabel("Vence").fill(`${dayOffset(-1)}T09:00`); // ya vencida
  await form.getByRole("button", { name: "Crear tarea" }).click();
  await expect(page.getByText("Tarea creada.")).toBeVisible();

  await page.getByRole("searchbox", { name: "Buscar" }).fill(title);
  const row = page.getByRole("row", { name: new RegExp(title) });
  await expect(row).toBeVisible();
  await expect(row.getByText("Vencida")).toBeVisible();

  await row
    .getByRole("combobox", { name: new RegExp(`Estado de «${title}»`) })
    .selectOption("in_progress");
  await expect(page.getByText(/pasó a en curso/)).toBeVisible();

  await page.getByRole("button", { name: "Tablero" }).click();
  const inProgress = page.getByRole("region", { name: /En curso/ });
  const card = inProgress.getByRole("listitem").filter({ hasText: title });
  await expect(card).toBeVisible();
  // Arrastre a otra columna.
  await page.waitForLoadState("networkidle"); // sin recargas del tablero a mitad del arrastre
  // Arrastre con ratón real y varios movimientos (un solo salto no siempre inicia el arrastre HTML5).
  // Se toma la tarjeta por su borde: un `<select>` o un botón no inician un arrastre.
  const from = (await card.boundingBox())!;
  const to = (await page.getByRole("region", { name: /Bloqueada/ }).boundingBox())!;
  await page.mouse.move(from.x + 6, from.y + 6);
  await page.mouse.down();
  await page.mouse.move(from.x + 16, from.y + 16, { steps: 5 });
  await page.mouse.move(to.x + to.width / 2, to.y + 40, { steps: 15 });
  await page.mouse.move(to.x + to.width / 2 + 2, to.y + 42, { steps: 3 });
  await page.mouse.up();
  await expect(page.getByRole("region", { name: /Bloqueada/ }).getByText(title)).toBeVisible();
  // Alternativa sin arrastre: el selector de la tarjeta.
  const blocked = page
    .getByRole("region", { name: /Bloqueada/ })
    .getByRole("listitem")
    .filter({ hasText: title });
  await blocked.getByRole("combobox").selectOption("completed");
  await expect(page.getByRole("region", { name: /Completada/ }).getByText(title)).toBeVisible();
  // Una transición que el backend rechaza se explica y la tarjeta vuelve a su sitio.
  const done = page
    .getByRole("region", { name: /Completada/ })
    .getByRole("listitem")
    .filter({ hasText: title });
  await done.getByRole("combobox").selectOption("blocked");
  await expect(
    page.getByText("Ese cambio de estado no está permitido desde el estado actual."),
  ).toBeVisible();
  await expect(page.getByRole("region", { name: /Completada/ }).getByText(title)).toBeVisible();
});

test("familia pastoral: la Secretaría crea una persona y una fecha especial; la consulta no ve la sección", async ({
  page,
  browser,
}) => {
  await loginAs(page, "SECRETARY");
  await page.goto("/familia-pastoral");
  await expect(page.getByRole("heading", { level: 1, name: "Familia pastoral" })).toBeVisible();
  const person = `Pastora de prueba ${RUN}`;

  await page.getByRole("button", { name: "Nueva persona" }).click();
  await page.getByRole("dialog").getByLabel("Nombre").fill(person);
  await page.getByRole("dialog").getByLabel("Parentesco").selectOption("pastor");
  await page.getByRole("dialog").getByRole("button", { name: "Agregar" }).click();
  await expect(page.getByText("Persona agregada.")).toBeVisible();
  await expect(
    page
      .getByRole("table", { name: "Personas de la familia pastoral" })
      .getByRole("cell", { name: person, exact: true }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Nueva fecha" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Título").fill(`Cumpleaños de ${person}`);
  await dialog.getByLabel("Persona").selectOption({ label: person });
  await dialog.getByLabel("Mes").selectOption("2");
  await dialog.getByLabel("Día", { exact: true }).fill("30");
  await dialog.getByRole("button", { name: "Agregar" }).click();
  await expect(dialog.getByText("Ese mes no tiene ese día.")).toBeVisible();
  await dialog.getByLabel("Día", { exact: true }).fill("29"); // 29 de febrero: válido (D-04)
  await dialog.getByRole("button", { name: "Agregar" }).click();
  await expect(page.getByText("Fecha agregada.")).toBeVisible();
  const dates = page.getByRole("table", { name: "Fechas especiales de la familia pastoral" });
  await expect(
    dates.getByRole("cell", { name: new RegExp(`^Cumpleaños de ${person}`) }).first(),
  ).toBeVisible();

  // La consulta (viewer) no tiene este permiso: ni el menú ni la URL ni la API.
  const context = await browser.newContext();
  const other = await context.newPage();
  await loginAs(other, "VIEWER");
  await other.goto("/familia-pastoral");
  await expect(other.getByText("No tiene acceso a esta sección")).toBeVisible();
  await expect(other.getByText(person)).toHaveCount(0);
  await context.close();
});

test("el panel de inicio muestra datos reales de eventos y tareas", async ({ page }) => {
  await loginAs(page, "SECRETARY");
  const events = page.getByRole("region", { name: "Próximos eventos" });
  await expect(events).toBeVisible();
  await expect(events).not.toContainText("Se mostrará aquí cuando");
  await expect(
    page.getByRole("region", { name: "Tareas pendientes y vencidas" }),
  ).not.toContainText("Se mostrará aquí cuando");
});

for (const [path, heading] of [
  ["/calendario", "Calendario"],
  ["/tareas", "Tareas"],
  ["/familia-pastoral", "Familia pastoral"],
  ["/notificaciones", "Notificaciones"],
] as const) {
  test(`accesibilidad (axe) y sin desbordes en ${path} con datos`, async ({ page }) => {
    await loginAs(page, "SECRETARY");
    for (const width of [375, 768, 1280]) {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
      await expect(page.getByText(/^Cargando/)).toHaveCount(0);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
      );
      expect(overflow, `desborde horizontal en ${path} a ${width}px`).toBe(false);
      if (width === 1280) await expectNoAxeViolations(page);
    }
  });
}
