import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SystemStatusView } from "@/features/system/components/system-status-view";

describe("SystemStatusView", () => {
  it("muestra el estado de carga", () => {
    render(<SystemStatusView state={{ kind: "loading" }} />);
    expect(screen.getByText(/Consultando/)).toBeInTheDocument();
  });

  it("anuncia el error como alerta accesible", () => {
    render(<SystemStatusView state={{ kind: "error" }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("No se pudo contactar con la API");
  });

  it("muestra versión y base de datos conectada", () => {
    render(
      <SystemStatusView
        state={{ kind: "ready", service: "ipuc-api", version: "0.1.0", database: "ok" }}
      />,
    );
    expect(screen.getByText("ipuc-api")).toBeInTheDocument();
    expect(screen.getByText("0.1.0")).toBeInTheDocument();
    expect(screen.getByText("Conectada")).toBeInTheDocument();
  });

  it("distingue base de datos no disponible con texto, no solo color", () => {
    render(
      <SystemStatusView
        state={{ kind: "ready", service: "ipuc-api", version: "0.1.0", database: "unavailable" }}
      />,
    );
    expect(screen.getByText("No disponible")).toBeInTheDocument();
  });
});
