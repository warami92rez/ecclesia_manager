import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithClient } from "@/test-utils";

const post = vi.fn();
vi.mock("@/services/api-client", () => ({
  api: { POST: (...a: unknown[]) => post(...a), GET: vi.fn() },
}));
vi.mock("@/services/notify", () => ({ notifySuccess: vi.fn(), notifyApiError: vi.fn() }));

import { ChangePasswordForm } from "./change-password-form";

async function fill(current: string, next: string, again: string) {
  await userEvent.type(screen.getByLabelText("Contraseña actual"), current);
  await userEvent.type(screen.getByLabelText("Nueva contraseña"), next);
  await userEvent.type(screen.getByLabelText("Repita la nueva contraseña"), again);
  await userEvent.click(screen.getByRole("button", { name: "Cambiar contraseña" }));
}

beforeEach(() => post.mockReset());

describe("ChangePasswordForm", () => {
  it("valida en el cliente sin llamar a la API", async () => {
    renderWithClient(<ChangePasswordForm />);
    await fill("actual-larga-123", "corta", "otra");
    expect(await screen.findByText(/al menos 12 caracteres/)).toBeInTheDocument();
    expect(screen.getByText("Las contraseñas no coinciden")).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });

  it("rechaza una nueva contraseña igual a la actual", async () => {
    renderWithClient(<ChangePasswordForm />);
    await fill("misma-clave-larga-1", "misma-clave-larga-1", "misma-clave-larga-1");
    expect(await screen.findByText(/distinta de la actual/)).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });

  it("envía solo la contraseña actual y la nueva (no la confirmación) y limpia el formulario", async () => {
    post.mockResolvedValue({ response: { ok: true } });
    renderWithClient(<ChangePasswordForm />);
    await fill("actual-larga-123", "nueva-clave-larga-9", "nueva-clave-larga-9");
    await waitFor(() => expect(post).toHaveBeenCalledOnce());
    expect(post).toHaveBeenCalledWith("/api/v1/auth/password/change", {
      body: { current_password: "actual-larga-123", new_password: "nueva-clave-larga-9" },
    });
    await waitFor(() => expect(screen.getByLabelText("Contraseña actual")).toHaveValue(""));
  });

  it("muestra el error del servidor en español", async () => {
    post.mockResolvedValue({ response: { ok: false }, error: { code: "wrong_current_password" } });
    renderWithClient(<ChangePasswordForm />);
    await fill("actual-incorrecta-1", "nueva-clave-larga-9", "nueva-clave-larga-9");
    expect(await screen.findByText("La contraseña actual no es correcta.")).toBeInTheDocument();
  });
});
