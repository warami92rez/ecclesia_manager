"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { SESSION_KEY, type Me } from "@/features/auth/api/use-session";
import { api } from "@/services/api-client";
import { setCsrfToken } from "@/services/csrf";

/** Los mutations lanzan el cuerpo del problema (problem+json) para que la UI lo traduzca. */
function fail(error: unknown): never {
  throw error ?? new Error("network");
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: { email: string; password: string }): Promise<Me> => {
      const { data, error } = await api.POST("/api/v1/auth/login", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: (me) => {
      setCsrfToken(me.csrf_token);
      queryClient.setQueryData(SESSION_KEY, me);
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (): Promise<void> => {
      const { response, error } = await api.POST("/api/v1/auth/logout");
      if (!response.ok) fail(error);
    },
    onSettled: () => {
      setCsrfToken(null);
      queryClient.clear();
    },
  });
}

export function useSelectOrganization() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (membershipId: string): Promise<Me> => {
      const { data, error } = await api.POST("/api/v1/auth/organization", {
        body: { membership_id: membershipId },
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: (me) => {
      setCsrfToken(me.csrf_token);
      // Los datos en caché pertenecen a la iglesia anterior: se descartan para no mostrarlos en la nueva.
      queryClient.clear();
      queryClient.setQueryData(SESSION_KEY, me);
    },
  });
}

export function useResetPassword() {
  return useMutation({
    mutationFn: async (body: { token: string; new_password: string }): Promise<void> => {
      const { response, error } = await api.POST("/api/v1/auth/password/reset", { body });
      if (!response.ok) fail(error);
    },
  });
}
