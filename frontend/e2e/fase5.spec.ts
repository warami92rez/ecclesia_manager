import AxeBuilder from "@axe-core/playwright";
import { execSync } from "node:child_process";

import { expect, test, type Page } from "@playwright/test";

import { env, loginAs, requireE2EData } from "./helpers";

// Fase 5: proyectos, finanzas y Secretaría contra el sistema real. La generación de facturas recurrentes necesita
// una pasada del worker (E2E_WORKER_CMD, ver docs/runbooks/desarrollo-local.md).
requireE2EData("SECRETARY", "VIEWER");

test.describe.configure({ mode: "serial" });
test.skip(({ isMobile }) => isMobile, "las pruebas que crean datos corren solo en escritorio");

const TZ = "America/Bogota";
const RUN = Date.now().toString(36);

function dayOffset(offsetDays: number): string {
  const base = new Date(Date.now() + offsetDays * 86_400_000);
  return new Intl.DateTimeFormat("en-CA", { timeZone: TZ }).format(base);
}

async function expectNoAxeViolations(page: Page) {
  // Los avisos efímeros se animan al entrar: se espera a que se vayan para no medir un fotograma intermedio.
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

const PROJECT = `Remodelación ${RUN}`;
const TASK = `Comprar pintura ${RUN}`;
const OBLIGATION = `Arriendo del salón ${RUN}`;
const BILL_SERIES = `Agua ${RUN}`;
const BILL_ONE = `Mantenimiento ${RUN}`;

test("proyectos: crear un proyecto, publicar una novedad y vincularle una tarea", async ({
  page,
}) => {
  await loginAs(page, "SECRETARY");
  await page.goto("/proyectos");
  await expect(page.getByRole("heading", { level: 1, name: "Proyectos" })).toBeVisible();

  await page.getByRole("button", { name: "Nuevo proyecto" }).click();
  const form = page.getByRole("dialog", { name: "Nuevo proyecto" });
  await form.getByRole("button", { name: "Crear proyecto" }).click();
  await expect(form.getByText("Escriba el nombre.")).toBeVisible();
  await form.getByLabel("Nombre").fill(PROJECT);
  await form.getByLabel("Tipo de meta").selectOption("budget");
  await form.getByLabel("Valor de la meta").fill("5000000");
  await form.getByRole("button", { name: "Crear proyecto" }).click();
  await expect(page.getByText("Proyecto creado.")).toBeVisible();

  const detail = page.getByRole("dialog");
  await expect(detail.getByText(PROJECT)).toBeVisible();
  await detail
    .getByRole("textbox", { name: "Novedad" })
    .fill("Se aprobó el presupuesto en la reunión.");
  await detail.getByRole("button", { name: "Publicar novedad" }).click();
  await expect(page.getByText("Novedad publicada.")).toBeVisible();
  await expect(detail.getByText("Se aprobó el presupuesto en la reunión.")).toBeVisible();
  await page.keyboard.press("Escape");

  // Una tarea puede pertenecer a un proyecto (D-08).
  await page.goto("/tareas");
  await page.getByRole("button", { name: "Nueva tarea" }).click();
  const task = page.getByRole("dialog", { name: "Nueva tarea" });
  await task.getByLabel("Título").fill(TASK);
  await task.getByLabel("Categoría").selectOption({ index: 1 });
  await task.getByLabel("Proyecto").selectOption({ label: PROJECT });
  await task.getByRole("button", { name: "Crear tarea" }).click();
  await expect(page.getByText("Tarea creada.")).toBeVisible();
  await page.getByRole("searchbox", { name: "Buscar" }).fill(TASK);
  await expect(page.getByRole("row", { name: new RegExp(TASK) })).toContainText(PROJECT);

  await page.goto("/proyectos");
  await page.getByRole("button", { name: PROJECT }).click();
  await expect(page.getByRole("dialog").getByText(TASK)).toBeVisible();
  await page.keyboard.press("Escape");
  await expectNoAxeViolations(page);
});

test("finanzas: obligación, pago parcial, rechazo por exceso, anulación y saldo derivado", async ({
  page,
}) => {
  await loginAs(page, "SECRETARY");
  await page.goto("/finanzas");
  await expect(page.getByRole("heading", { level: 1, name: "Finanzas" })).toBeVisible();
  await expect(page.getByText(/Informativo — no es contabilidad/).first()).toBeVisible();

  await page.getByRole("button", { name: "Nueva obligación" }).click();
  const form = page.getByRole("dialog", { name: "Nueva obligación" });
  await form.getByLabel("Concepto").fill(OBLIGATION);
  await form.getByLabel("Valor total").fill("1250000");
  await form.getByRole("button", { name: "Registrar obligación" }).click();
  await expect(form.getByText("Elija la fecha de vencimiento.")).toBeVisible();
  await form.getByLabel("Fecha de vencimiento").fill(dayOffset(10));
  await form.getByRole("button", { name: "Registrar obligación" }).click();
  await expect(page.getByText("Obligación registrada.")).toBeVisible();

  const detail = page.getByRole("dialog");
  await expect(detail.getByText("Pendiente").first()).toBeVisible();
  const pay = detail.getByRole("form", { name: "Registrar un pago" });
  await pay.getByLabel("Valor pagado").fill("500000");
  await pay.getByLabel("Fecha del pago").fill(dayOffset(0));
  await pay.getByRole("button", { name: "Registrar pago" }).click();
  await expect(page.getByText("Pago registrado.")).toBeVisible();
  await expect(detail.getByText("Parcial").first()).toBeVisible();
  await expect(detail.getByText(/Saldo:/)).toContainText("750.000");

  // El servidor rechaza un pago mayor que el saldo (D-09) y lo explica.
  await pay.getByLabel("Valor pagado").fill("900000");
  await pay.getByLabel("Fecha del pago").fill(dayOffset(0));
  await pay.getByRole("button", { name: "Registrar pago" }).click();
  await expect(detail.getByRole("alert")).toBeVisible();
  await expect(detail.getByText(/Saldo:/)).toContainText("750.000");

  // Anular exige un motivo y recalcula el saldo; el pago no se borra.
  await detail.getByRole("button", { name: /Anular el pago de/ }).click();
  const voidDialog = page.getByRole("dialog", { name: "Anular pago" });
  await expect(voidDialog.getByRole("button", { name: "Anular pago" })).toBeDisabled();
  await voidDialog.getByLabel("Motivo de la anulación").fill("Valor equivocado");
  await voidDialog.getByRole("button", { name: "Anular pago" }).click();
  await expect(page.getByText("Pago anulado.")).toBeVisible();
  await expect(detail.getByText("Valor equivocado")).toBeVisible();
  await expect(detail.getByText(/Saldo:/)).toContainText("1.250.000");
  await page.keyboard.press("Escape");
  await expectNoAxeViolations(page);
});

test("Secretaría: factura recurrente → el worker genera la factura → valor y pago", async ({
  page,
}) => {
  test.skip(!env("E2E_WORKER_CMD"), "Falta E2E_WORKER_CMD (una pasada del worker)");
  await loginAs(page, "SECRETARY");
  await page.goto("/secretaria");
  await expect(page.getByRole("heading", { level: 1, name: "Secretaría" })).toBeVisible();

  await page.getByRole("button", { name: "Facturas recurrentes" }).click();
  await page.getByRole("button", { name: "Nueva factura recurrente" }).click();
  const form = page.getByRole("dialog", { name: "Nueva factura recurrente" });
  await form.getByLabel("Concepto").fill(BILL_SERIES);
  await form.getByLabel("Categoría").selectOption({ index: 1 });
  await form.getByLabel("Día de vencimiento de cada mes").fill("28");
  await form.getByLabel("Desde").fill(dayOffset(0));
  await form.getByRole("button", { name: "Crear factura recurrente" }).click();
  await expect(page.getByRole("row", { name: new RegExp(BILL_SERIES) })).toBeVisible();

  execSync(env("E2E_WORKER_CMD"), { stdio: "pipe", shell: "/bin/bash" });
  // Idempotencia: una segunda pasada no duplica las facturas.
  execSync(env("E2E_WORKER_CMD"), { stdio: "pipe", shell: "/bin/bash" });

  await page.getByRole("button", { name: "Facturas", exact: true }).click();
  await page.getByRole("searchbox", { name: "Buscar" }).fill(BILL_SERIES);
  const rows = page.getByRole("row", { name: new RegExp(BILL_SERIES) });
  await expect(rows.first()).toBeVisible();
  const total = await rows.count();
  const periods = new Set<string>();
  for (let i = 0; i < total; i++) periods.add((await rows.nth(i).innerText()).replace(/\s+/g, " "));
  expect(periods.size, "sin periodos duplicados").toBe(total);
  await expect(rows.first()).toContainText("Por confirmar");

  // Con el valor desconocido no se puede pagar; se confirma el valor y luego se paga.
  await rows
    .first()
    .getByRole("button", { name: new RegExp(BILL_SERIES) })
    .click();
  const detail = page.getByRole("dialog");
  await expect(detail.getByRole("form", { name: "Registrar un pago" })).toHaveCount(0);
  await detail
    .getByRole("button", { name: /Editar|Confirmar el valor/ })
    .first()
    .click();
  await detail.getByLabel("Valor facturado").fill("84500");
  await detail.getByRole("button", { name: "Guardar cambios" }).click();
  await expect(page.getByText("Factura actualizada.")).toBeVisible();
  const pay = page.getByRole("dialog").getByRole("form", { name: "Registrar un pago" });
  await pay.getByLabel("Valor pagado").fill("84500");
  await pay.getByLabel("Fecha del pago").fill(dayOffset(0));
  await pay.getByRole("button", { name: "Registrar pago" }).click();
  await expect(page.getByText("Pago registrado.")).toBeVisible();
  await expect(page.getByRole("dialog").getByText("Pagada").first()).toBeVisible();
  await page.keyboard.press("Escape");
  await expectNoAxeViolations(page);
});

test("Secretaría: una factura puntual con valor se registra y aparece en el panel", async ({
  page,
}) => {
  await loginAs(page, "SECRETARY");
  await page.goto("/secretaria");
  await page.getByRole("button", { name: "Nueva factura" }).click();
  const form = page.getByRole("dialog", { name: "Nueva factura" });
  await form.getByLabel("Concepto").fill(BILL_ONE);
  await form.getByLabel("Categoría").selectOption({ index: 1 });
  await form.getByLabel("Fecha de vencimiento").fill(dayOffset(5));
  await form.getByLabel("Valor facturado").fill("230000");
  await form.getByRole("button", { name: "Registrar factura" }).click();
  await expect(page.getByText("Factura registrada.")).toBeVisible();
  await page.keyboard.press("Escape");

  await page.goto("/");
  await expect(
    page.getByRole("region", { name: "Servicios y facturas pendientes" }),
  ).not.toContainText("Se mostrará aquí cuando");
  await expect(page.getByRole("region", { name: "Compromisos por vencer" })).toContainText(
    OBLIGATION,
  );
});

test("el rol de solo lectura ve proyectos pero no finanzas ni Secretaría", async ({ page }) => {
  await loginAs(page, "VIEWER");
  await page.goto("/proyectos");
  await expect(page.getByRole("heading", { level: 1, name: "Proyectos" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Nuevo proyecto" })).toHaveCount(0);
  for (const path of ["/finanzas", "/secretaria"]) {
    await page.goto(path);
    await expect(page.getByText("No tiene acceso a esta sección")).toBeVisible();
  }
});
