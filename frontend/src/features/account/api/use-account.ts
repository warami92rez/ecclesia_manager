"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type SessionInfo = components["schemas"]["SessionOut"];

const SESSIONS_KEY = ["account", "sessions"] as const;

function fail(error: unknown): never {
  throw error ?? new Error("network");
}

export function useMySessions() {
  return useQuery({
    queryKey: SESSIONS_KEY,
    queryFn: async (): Promise<SessionInfo[]> => {
      const { data, error } = await api.GET("/api/v1/auth/sessions");
      if (!data) fail(error);
      return data;
    },
  });
}

export function useRevokeSession() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (sessionId: string): Promise<void> => {
      const { response, error } = await api.DELETE("/api/v1/auth/sessions/{session_id}", {
        params: { path: { session_id: sessionId } },
      });
      if (!response.ok) fail(error);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: SESSIONS_KEY }),
  });
}

export function useRevokeOtherSessions() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (): Promise<number> => {
      const { data, error } = await api.POST("/api/v1/auth/sessions/revoke-others");
      if (!data) fail(error);
      return data.revoked;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: SESSIONS_KEY }),
  });
}

export function useChangePassword() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: { current_password: string; new_password: string }): Promise<void> => {
      const { response, error } = await api.POST("/api/v1/auth/password/change", { body });
      if (!response.ok) fail(error);
    },
    // El backend cierra las demás sesiones: la lista cambió.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: SESSIONS_KEY }),
  });
}
