import { expect, test } from "@playwright/test";

test("la página de inicio muestra el estado real de la API y la base de datos", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "IPUC Barrios Unidos" })).toBeVisible();
  await expect(page.getByText("ipuc-api")).toBeVisible();
  await expect(page.getByText("Conectada")).toBeVisible();
});

test("los health checks del frontend y de la API (vía proxy) responden", async ({ request }) => {
  expect((await request.get("/healthz")).ok()).toBe(true);
  const status = await request.get("/api/v1/system/status");
  expect(status.ok()).toBe(true);
  expect(status.headers()["x-request-id"]).toBeTruthy();
});

test("sin tokens ni datos de sesión en localStorage", async ({ page }) => {
  await page.goto("/");
  const keys = await page.evaluate(() => Object.keys(window.localStorage));
  expect(keys).toEqual([]);
});

test("es usable en pantalla móvil sin desbordes horizontales", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 700 });
  await page.goto("/");
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  expect(overflow).toBe(false);
});
