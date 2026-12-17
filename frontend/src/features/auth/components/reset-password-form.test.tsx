import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ResetPasswordForm } from "@/features/auth/components/reset-password-form";
import { renderWithClient } from "@/test-utils";

let token: string | null = null;
vi.mock("next/navigation", () => ({
  useSearchParams: () => ({ get: (k: string) => (k === "token" ? token : null) }),
}));
vi.mock("next/link", () => ({
  default: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

const post = vi.fn();
vi.mock("@/services/api-client", () => ({
  api: { POST: (...args: unknown[]) => post(...args) },
}));

const GOOD = "una contraseña muy larga";

beforeEach(() => {
  post.mockReset();
  token = "t".repeat(43);
});

describe("ResetPasswordForm", () => {
  it("sin token muestra que el enlace no es válido", () => {
    token = null;
    renderWithClient(<ResetPasswordForm />);
    expect(screen.getByRole("alert")).toHaveTextContent("Este enlace no es válido");
    expect(screen.queryByLabelText("Nueva contraseña")).not.toBeInTheDocument();
  });

  it("exige 12 caracteres y que ambas contraseñas coincidan", async () => {
    renderWithClient(<ResetPasswordForm />);
    await userEvent.type(screen.getByLabelText("Nueva contraseña"), "corta");
    await userEvent.type(screen.getByLabelText("Repita la contraseña"), "otra");
    await userEvent.click(screen.getByRole("button", { name: "Guardar contraseña" }));
    expect(await screen.findByText(/al menos 12 caracteres/)).toBeInTheDocument();
    expect(screen.getByText("Las contraseñas no coinciden")).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });

  it("envía el token y la nueva contraseña y muestra el éxito", async () => {
    post.mockResolvedValue({ response: { ok: true }, error: undefined });
    renderWithClient(<ResetPasswordForm />);
    await userEvent.type(screen.getByLabelText("Nueva contraseña"), GOOD);
    await userEvent.type(screen.getByLabelText("Repita la contraseña"), GOOD);
    await userEvent.click(screen.getByRole("button", { name: "Guardar contraseña" }));
    expect(await screen.findByText(/Su contraseña fue cambiada/)).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/api/v1/auth/password/reset", {
      body: { token: "t".repeat(43), new_password: GOOD },
    });
    expect(screen.getByRole("link", { name: "Ir a iniciar sesión" })).toHaveAttribute(
      "href",
      "/login",
    );
  });

  it("muestra el error de un enlace vencido o ya usado", async () => {
    post.mockResolvedValue({ response: { ok: false }, error: { code: "invalid_reset_token" } });
    renderWithClient(<ResetPasswordForm />);
    await userEvent.type(screen.getByLabelText("Nueva contraseña"), GOOD);
    await userEvent.type(screen.getByLabelText("Repita la contraseña"), GOOD);
    await userEvent.click(screen.getByRole("button", { name: "Guardar contraseña" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/ya fue usado/);
  });
});
