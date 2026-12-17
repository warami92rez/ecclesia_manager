import { afterEach, describe, expect, it } from "vitest";

import { csrfMiddleware } from "@/services/api-client";
import { setCsrfToken } from "@/services/csrf";

function run(method: string) {
  const request = new Request("http://localhost/api/v1/x", { method });
  const result = csrfMiddleware.onRequest!({
    request,
  } as Parameters<NonNullable<typeof csrfMiddleware.onRequest>>[0]);
  return result as Request;
}

describe("csrfMiddleware", () => {
  afterEach(() => setCsrfToken(null));

  it("añade X-CSRF-Token a las peticiones que modifican datos", () => {
    setCsrfToken("token-123");
    for (const method of ["POST", "PUT", "PATCH", "DELETE"]) {
      expect(run(method).headers.get("X-CSRF-Token")).toBe("token-123");
    }
  });

  it("no lo añade a lecturas ni cuando no hay sesión", () => {
    setCsrfToken("token-123");
    expect(run("GET").headers.get("X-CSRF-Token")).toBeNull();
    setCsrfToken(null);
    expect(run("POST").headers.get("X-CSRF-Token")).toBeNull();
  });
});
