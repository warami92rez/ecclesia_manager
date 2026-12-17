import { defineConfig, devices } from "@playwright/test";

// Las pruebas e2e se ejecutan contra el sistema real (frontend + backend + PostgreSQL), sin interceptar la API.
// Arranque previo: docker compose up (o ver README). La URL se puede cambiar con E2E_BASE_URL.
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    trace: "off",
    // Solo para entornos sin descarga de navegadores (p. ej. contenedores del agente). En CI se usa
    // `npx playwright install chromium` y esta variable queda sin definir.
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || undefined },
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
});
