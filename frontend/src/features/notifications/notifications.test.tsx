import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithClient } from "@/test-utils";

const get = vi.fn();
const post = vi.fn();
vi.mock("@/services/api-client", () => ({
  api: { GET: (...a: unknown[]) => get(...a), POST: (...a: unknown[]) => post(...a) },
}));
vi.mock("@/services/notify", () => ({ notifySuccess: vi.fn(), notifyApiError: vi.fn() }));

import { hrefFor } from "./api/use-notifications";
import { NotificationsPageContent } from "./components/notifications-page-content";

const item = (over: Record<string, unknown> = {}) => ({
  id: "n1",
  type: "event_reminder",
  title: "Culto dominical: en 7 días",
  body: null,
  entity_type: "event",
  entity_id: "e1",
  read: false,
  created_at: "2026-03-01T12:00:00Z",
  ...over,
});

beforeEach(() => {
  get.mockReset();
  post.mockReset();
});

describe("NotificationsPageContent", () => {
  it("lista los avisos sin leer con texto accesible y enlace a su módulo", async () => {
    get.mockResolvedValue({ data: { items: [item()], unread_count: 1 } });
    renderWithClient(<NotificationsPageContent />);
    const link = await screen.findByRole("link", { name: /Culto dominical/ });
    expect(link).toHaveAttribute("href", "/calendario");
    expect(screen.getByText("1 sin leer")).toBeInTheDocument();
  });

  it("marca una como leída", async () => {
    get.mockResolvedValue({ data: { items: [item()], unread_count: 1 } });
    post.mockResolvedValue({ response: { ok: true } });
    renderWithClient(<NotificationsPageContent />);
    await userEvent.click(
      await screen.findByRole("button", { name: /Marcar como leída: Culto dominical/ }),
    );
    await waitFor(() =>
      expect(post).toHaveBeenCalledWith("/api/v1/notifications/{notification_id}/read", {
        params: { path: { notification_id: "n1" } },
      }),
    );
  });

  it("sin avisos muestra un estado vacío y desactiva «marcar todas»", async () => {
    get.mockResolvedValue({ data: { items: [], unread_count: 0 } });
    renderWithClient(<NotificationsPageContent />);
    expect(await screen.findByText("No tiene notificaciones")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Marcar todas como leídas" })).toBeDisabled();
  });

  it("ante un error ofrece reintentar", async () => {
    get.mockResolvedValue({ data: undefined, error: { code: "internal_error" } });
    renderWithClient(<NotificationsPageContent />);
    expect(await screen.findByRole("button", { name: "Reintentar" })).toBeInTheDocument();
  });
});

describe("hrefFor", () => {
  it("lleva cada aviso a su módulo", () => {
    expect(hrefFor({ entity_type: "task" })).toBe("/tareas");
    expect(hrefFor({ entity_type: "special_date" })).toBe("/familia-pastoral");
    expect(hrefFor({ entity_type: null })).toBeNull();
  });
});
