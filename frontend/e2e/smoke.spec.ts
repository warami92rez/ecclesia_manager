import { expect, test } from "@playwright/test";

test("la pantalla de acceso carga con la identidad de la iglesia", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "IPUC Barrios Unidos" })).toBeVisible();
  await expect(page.getByLabel("Correo electrónico")).toBeVisible();
});

test("los health checks del frontend y de la API (vía proxy) responden", async ({ request }) => {
  expect((await request.get("/healthz")).ok()).toBe(true);
  const status = await request.get("/api/v1/system/status");
  expect(status.ok()).toBe(true);
  expect(status.headers()["x-request-id"]).toBeTruthy();
  expect(status.headers()["cache-control"]).toBe("no-store");
  expect((await status.json()).database).toBe("ok");
});

test("sin tokens ni datos de sesión en localStorage", async ({ page }) => {
  await page.goto("/login");
  const keys = await page.evaluate(() => Object.keys(window.localStorage));
  expect(keys).toEqual([]);
});

test("es usable en pantalla móvil sin desbordes horizontales", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 700 });
  await page.goto("/login");
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  expect(overflow).toBe(false);
});
