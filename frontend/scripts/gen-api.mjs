// Regenera openapi.json (desde el backend, sin BD) y los tipos TypeScript. Uso: npm run gen:api
import { spawnSync } from "node:child_process";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const run = (cmd, args, cwd) => {
  const result = spawnSync(cmd, args, { cwd, stdio: "inherit" });
  if (result.status !== 0) process.exit(result.status ?? 1);
};

run(
  "uv",
  ["run", "python", "-m", "app.cli.export_openapi", resolve(root, "openapi.json")],
  resolve(root, "../backend"),
);
run("npx", ["openapi-typescript", "openapi.json", "-o", "src/types/api.d.ts"], root);
