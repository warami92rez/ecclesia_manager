import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ErrorScreen } from "./error-screen";

describe("ErrorScreen", () => {
  it("muestra título, descripción y acciones sin detalles técnicos", () => {
    render(
      <ErrorScreen
        code="404"
        title="No encontramos esa página"
        description="Revise el enlace"
        actions={<button>Inicio</button>}
      />,
    );
    expect(
      screen.getByRole("heading", { level: 1, name: "No encontramos esa página" }),
    ).toBeInTheDocument();
    expect(screen.getByText("404")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Inicio" })).toBeInTheDocument();
  });
});
