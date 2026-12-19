import AxeBuilder from "@axe-core/playwright";

import { expect, test } from "@playwright/test";

import { loginAs, requireE2EData } from "./helpers";

// Solo lectura: se corre en escritorio y en móvil (Pixel 7). Muestra los datos que dejen las demás pruebas.
requireE2EData("SECRETARY");

for (const path of ["/reuniones", "/configuracion"]) {
  test(`accesibilidad (axe) y sin desbordes en ${path}`, async ({ page }) => {
    await loginAs(page, "SECRETARY");
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByText(/Cargando/)).toHaveCount(0);
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .exclude("#__next-route-announcer__")
      .analyze();
    expect(
      results.violations.map(
        (v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`,
      ),
    ).toEqual([]);
    for (const width of [375, 768, 1280]) {
      await page.setViewportSize({ width, height: 900 });
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
      );
      expect(overflow, `desborde horizontal a ${width}px`).toBe(false);
    }
  });
}

// La administración ve además las pestañas de personas, categorías e iglesia.
requireE2EData("ADMIN");
for (const tab of ["Iglesia", "Categorías", "Personas"]) {
  test(`configuración (${tab}): axe y sin desbordes`, async ({ page }) => {
    await loginAs(page, "ADMIN");
    await page.goto("/configuracion");
    await page.getByRole("tab", { name: tab }).click();
    await expect(page.getByText(/Cargando/)).toHaveCount(0);
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .exclude("#__next-route-announcer__")
      .analyze();
    expect(
      results.violations.map(
        (v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`,
      ),
    ).toEqual([]);
    for (const width of [375, 768, 1280]) {
      await page.setViewportSize({ width, height: 900 });
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
      );
      expect(overflow, `desborde horizontal a ${width}px`).toBe(false);
    }
  });
}
