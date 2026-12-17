import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

import { blend, contrastRatio } from "@/lib/contrast";

/** Lee los tokens de `:root` en globals.css: la prueba verifica lo que realmente se publica. */
function tokens(): Record<string, string> {
  const css = readFileSync(resolve(__dirname, "../app/globals.css"), "utf8");
  const root = /:root\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
  return Object.fromEntries(
    [...root.matchAll(/--([a-z-]+):\s*(#[0-9a-fA-F]{6});/g)].map((m) => [m[1]!, m[2]!]),
  );
}

const t = tokens();
const AA_TEXT = 4.5;
const AA_UI = 3;

describe("tokens de diseño: contraste WCAG AA", () => {
  it("lee todos los tokens esperados", () => {
    for (const name of [
      "background",
      "foreground",
      "card",
      "primary",
      "primary-foreground",
      "muted",
      "muted-foreground",
      "accent",
      "accent-foreground",
      "destructive",
      "success",
      "warning",
      "ring",
      "border",
    ]) {
      expect(t[name], name).toBeDefined();
    }
  });

  it.each([
    ["foreground", "background"],
    ["card-foreground", "card"],
    ["primary-foreground", "primary"],
    ["secondary-foreground", "secondary"],
    ["muted-foreground", "background"],
    ["muted-foreground", "card"],
    ["muted-foreground", "muted"],
    ["accent-foreground", "accent"],
    ["primary", "card"],
    ["primary", "background"],
    ["destructive", "card"],
    ["success", "card"],
    ["warning", "card"],
  ])("texto %s sobre %s cumple 4.5:1", (fg, bg) => {
    expect(contrastRatio(t[fg]!, t[bg]!)).toBeGreaterThanOrEqual(AA_TEXT);
  });

  it.each(["destructive", "success", "warning"])(
    "texto %s sobre su fondo translúcido (10%) cumple 4.5:1",
    (name) => {
      const tint = blend(t[name]!, t.card!, 0.1);
      expect(contrastRatio(t[name]!, tint)).toBeGreaterThanOrEqual(AA_TEXT);
    },
  );

  it("el texto blanco sobre destructive (botón) cumple 4.5:1", () => {
    expect(contrastRatio("#ffffff", t.destructive!)).toBeGreaterThanOrEqual(AA_TEXT);
  });

  it("el anillo de foco es distinguible (3:1)", () => {
    expect(contrastRatio(t.ring!, t.background!)).toBeGreaterThanOrEqual(AA_UI);
    expect(contrastRatio(t.ring!, t.card!)).toBeGreaterThanOrEqual(AA_UI);
  });

  it("el borde de los campos de formulario se distingue del fondo (WCAG 1.4.11, 3:1)", () => {
    expect(contrastRatio(t.input!, t.card!)).toBeGreaterThanOrEqual(AA_UI);
  });

  it("el dorado de acento se usa solo como decoración (no como texto sobre blanco)", () => {
    // Documenta la limitación: sobre fondo claro NO alcanza 4.5:1, por eso nunca se usa como color de texto.
    expect(contrastRatio(t.accent!, t.card!)).toBeLessThan(AA_TEXT);
  });
});
