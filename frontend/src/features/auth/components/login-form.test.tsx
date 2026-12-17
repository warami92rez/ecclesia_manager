import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { LoginForm } from "@/features/auth/components/login-form";
import { renderWithClient } from "@/test-utils";

const replace = vi.fn();
let nextParam: string | null = null;
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  useSearchParams: () => ({ get: (k: string) => (k === "next" ? nextParam : null) }),
}));

const post = vi.fn();
vi.mock("@/services/api-client", () => ({
  api: { POST: (...args: unknown[]) => post(...args) },
}));

const ME = {
  user: { id: "u", email: "a@b.co", full_name: "Ana", is_platform_admin: false },
  organization: { id: "o", name: "Iglesia", short_name: "I" },
  role: "secretary",
  permissions: [],
  memberships: [],
  csrf_token: "csrf",
};

beforeEach(() => {
  replace.mockReset();
  post.mockReset();
  nextParam = null;
});

describe("LoginForm", () => {
  it("valida los campos antes de llamar a la API", async () => {
    renderWithClient(<LoginForm />);
    await userEvent.click(screen.getByRole("button", { name: "Ingresar" }));
    expect(await screen.findByText("Escriba su correo electrónico")).toBeInTheDocument();
    expect(screen.getByText("Escriba su contraseña")).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });

  it("rechaza un correo con formato inválido", async () => {
    renderWithClient(<LoginForm />);
    await userEvent.type(screen.getByLabelText("Correo electrónico"), "no-es-correo");
    await userEvent.type(screen.getByLabelText("Contraseña"), "x");
    await userEvent.click(screen.getByRole("button", { name: "Ingresar" }));
    expect(await screen.findByText("Escriba un correo válido")).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });

  it("inicia sesión y redirige a la página de inicio", async () => {
    post.mockResolvedValue({ data: ME, error: undefined });
    renderWithClient(<LoginForm />);
    await userEvent.type(screen.getByLabelText("Correo electrónico"), "  ana@iglesia.org ");
    await userEvent.type(screen.getByLabelText("Contraseña"), "una contraseña larga");
    await userEvent.click(screen.getByRole("button", { name: "Ingresar" }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
    expect(post).toHaveBeenCalledWith("/api/v1/auth/login", {
      body: { email: "ana@iglesia.org", password: "una contraseña larga" },
    });
  });

  it("vuelve a la página pedida (?next) solo si es una ruta interna", async () => {
    post.mockResolvedValue({ data: ME, error: undefined });
    nextParam = "https://evil.example";
    renderWithClient(<LoginForm />);
    await userEvent.type(screen.getByLabelText("Correo electrónico"), "ana@iglesia.org");
    await userEvent.type(screen.getByLabelText("Contraseña"), "x");
    await userEvent.click(screen.getByRole("button", { name: "Ingresar" }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
  });

  it("muestra el error de credenciales sin revelar si el correo existe", async () => {
    post.mockResolvedValue({ data: undefined, error: { code: "invalid_credentials" } });
    renderWithClient(<LoginForm />);
    await userEvent.type(screen.getByLabelText("Correo electrónico"), "ana@iglesia.org");
    await userEvent.type(screen.getByLabelText("Contraseña"), "mala");
    await userEvent.click(screen.getByRole("button", { name: "Ingresar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Correo o contraseña incorrectos.");
    expect(replace).not.toHaveBeenCalled();
  });

  it("informa el bloqueo temporal", async () => {
    post.mockResolvedValue({ data: undefined, error: { code: "too_many_attempts" } });
    renderWithClient(<LoginForm />);
    await userEvent.type(screen.getByLabelText("Correo electrónico"), "ana@iglesia.org");
    await userEvent.type(screen.getByLabelText("Contraseña"), "x");
    await userEvent.click(screen.getByRole("button", { name: "Ingresar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Demasiados intentos/);
  });
});
