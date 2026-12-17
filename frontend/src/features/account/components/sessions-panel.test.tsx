import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { SessionInfo } from "@/features/account/api/use-account";

import { describeUserAgent, SessionsPanel } from "./sessions-panel";

const CHROME_WIN =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36";
const SAFARI_IOS =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605 Version/17 Mobile Safari/604";

const session = (over: Partial<SessionInfo>): SessionInfo => ({
  id: "s1",
  created_at: "2026-12-17T14:00:00Z",
  last_seen_at: "2026-12-17T15:00:00Z",
  user_agent: CHROME_WIN,
  ip: null,
  current: false,
  ...over,
});

describe("describeUserAgent", () => {
  it.each([
    [CHROME_WIN, "Chrome en Windows"],
    [SAFARI_IOS, "Safari en iOS"],
    ["Mozilla/5.0 (Android 14) Chrome/120 Mobile", "Chrome en Android"],
    ["Mozilla/5.0 (Windows) Edg/120 Chrome/120", "Edge en Windows"],
    [null, "Dispositivo desconocido"],
    ["", "Dispositivo desconocido"],
  ])("%s → %s", (ua, expected) => {
    expect(describeUserAgent(ua)).toBe(expected);
  });

  it("nunca devuelve la cadena completa del navegador", () => {
    expect(describeUserAgent(CHROME_WIN)).not.toContain("Mozilla");
  });
});

describe("SessionsPanel", () => {
  const sessions = [
    session({ id: "cur", current: true }),
    session({ id: "o1", user_agent: SAFARI_IOS }),
  ];

  it("marca la sesión actual y no permite cerrarla desde la lista", () => {
    render(
      <SessionsPanel
        sessions={sessions}
        timeZone="America/Bogota"
        onRevoke={vi.fn()}
        onRevokeOthers={vi.fn()}
      />,
    );
    expect(screen.getByText("Esta sesión")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /^Cerrar sesión/ })).toHaveLength(1);
  });

  it("pide confirmación antes de cerrar otra sesión", async () => {
    const onRevoke = vi.fn();
    render(
      <SessionsPanel
        sessions={sessions}
        timeZone="America/Bogota"
        onRevoke={onRevoke}
        onRevokeOthers={vi.fn()}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: /Cerrar sesión de Safari en iOS/ }));
    expect(onRevoke).not.toHaveBeenCalled();
    const dialog = screen.getByRole("dialog", { name: "¿Cerrar esta sesión?" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Cerrar sesión" }));
    expect(onRevoke).toHaveBeenCalledWith("o1");
  });

  it("cancelar no cierra nada", async () => {
    const onRevoke = vi.fn();
    render(
      <SessionsPanel
        sessions={sessions}
        timeZone="America/Bogota"
        onRevoke={onRevoke}
        onRevokeOthers={vi.fn()}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: /Cerrar sesión de/ }));
    await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(onRevoke).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("cierra las otras sesiones tras confirmar", async () => {
    const onRevokeOthers = vi.fn();
    render(
      <SessionsPanel
        sessions={sessions}
        timeZone="America/Bogota"
        onRevoke={vi.fn()}
        onRevokeOthers={onRevokeOthers}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Cerrar las otras sesiones (1)" }));
    await userEvent.click(screen.getByRole("button", { name: "Cerrar las otras" }));
    expect(onRevokeOthers).toHaveBeenCalledOnce();
  });

  it("sin otras sesiones lo dice y no ofrece cerrarlas", () => {
    render(
      <SessionsPanel
        sessions={[session({ current: true })]}
        timeZone="America/Bogota"
        onRevoke={vi.fn()}
        onRevokeOthers={vi.fn()}
      />,
    );
    expect(screen.getByText("No tiene otras sesiones abiertas.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Cerrar las otras/ })).toBeNull();
  });
});
