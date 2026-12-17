"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/services/api-client";
import { setCsrfToken } from "@/services/csrf";
import type { components } from "@/types/api";

export type Me = components["schemas"]["MeResponse"];

export type SessionState =
  | { status: "loading" }
  | { status: "anonymous" }
  | { status: "error" }
  | { status: "authenticated"; me: Me };

export const SESSION_KEY = ["session"] as const;

/** Sesión actual (null = sin sesión). Un 401 no es un error: es el estado «anónimo». */
export function useSession(): SessionState {
  const query = useQuery({
    queryKey: SESSION_KEY,
    queryFn: async (): Promise<Me | null> => {
      const { data, response } = await api.GET("/api/v1/auth/me");
      if (response.status === 401) {
        setCsrfToken(null);
        return null;
      }
      if (!data) throw new Error("No se pudo consultar la sesión");
      setCsrfToken(data.csrf_token);
      return data;
    },
    retry: false,
    staleTime: 30_000,
  });
  if (query.isPending) return { status: "loading" };
  if (query.isError) return { status: "error" };
  return query.data ? { status: "authenticated", me: query.data } : { status: "anonymous" };
}
