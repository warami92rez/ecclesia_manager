"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type ChurchSettings = components["schemas"]["OrganizationSettingsFull"];
export type ChurchSettingsBody = components["schemas"]["OrganizationSettingsBody"];
export type Person = components["schemas"]["app__schemas__admin__UserOut"];
export type InviteBody = components["schemas"]["InviteBody"];
export type InviteResult = components["schemas"]["InviteOut"];
export type ResetLink = components["schemas"]["ResetTokenOut"];
export type RoleName = Person["role"];
export type AdminCategory = components["schemas"]["CategoryAdminOut"];
export type CategoryScope = AdminCategory["scope"];
export type Preferences = components["schemas"]["PreferencesOut"];
export type NotificationType = components["schemas"]["PreferenceOut"]["type"];

function fail(error: unknown): never {
  throw error ?? new Error("network");
}

// ---------------------------------------------------------------- ajustes de la iglesia
export function useChurchSettings() {
  return useQuery({
    queryKey: ["settings", "church"],
    queryFn: async (): Promise<ChurchSettings> => {
      const { data, error } = await api.GET("/api/v1/settings/organization");
      if (!data) fail(error);
      return data;
    },
  });
}

export function useSaveChurchSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: ChurchSettingsBody): Promise<ChurchSettings> => {
      const { data, error } = await api.PUT("/api/v1/settings/organization", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: ["settings"] }),
        queryClient.invalidateQueries({ queryKey: ["lookups"] }),
        queryClient.invalidateQueries({ queryKey: ["auth"] }),
      ]),
  });
}

// ---------------------------------------------------------------- personas con acceso
export function usePeople() {
  return useQuery({
    queryKey: ["settings", "people"],
    queryFn: async (): Promise<Person[]> => {
      const { data, error } = await api.GET("/api/v1/users");
      if (!data) fail(error);
      return data;
    },
  });
}

function useInvalidatePeople() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["settings", "people"] }),
      queryClient.invalidateQueries({ queryKey: ["lookups", "members"] }),
    ]);
}

export function useInvite() {
  const invalidate = useInvalidatePeople();
  return useMutation({
    mutationFn: async (body: InviteBody): Promise<InviteResult> => {
      const { data, error } = await api.POST("/api/v1/users", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useChangeRole() {
  const invalidate = useInvalidatePeople();
  return useMutation({
    mutationFn: async (input: { membershipId: string; role: RoleName }): Promise<Person> => {
      const { data, error } = await api.PUT("/api/v1/users/{membership_id}/role", {
        params: { path: { membership_id: input.membershipId } },
        body: { role: input.role },
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useSetActive() {
  const invalidate = useInvalidatePeople();
  return useMutation({
    mutationFn: async (input: { membershipId: string; active: boolean }): Promise<Person> => {
      const path = input.active
        ? "/api/v1/users/{membership_id}/reactivate"
        : "/api/v1/users/{membership_id}/deactivate";
      const { data, error } = await api.POST(path, {
        params: { path: { membership_id: input.membershipId } },
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useIssueResetLink() {
  return useMutation({
    mutationFn: async (userId: string): Promise<ResetLink> => {
      const { data, error } = await api.POST("/api/v1/users/{user_id}/password-reset", {
        params: { path: { user_id: userId } },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

// ---------------------------------------------------------------- categorías
export function useAdminCategories(scope: CategoryScope) {
  return useQuery({
    queryKey: ["settings", "categories", scope],
    queryFn: async (): Promise<AdminCategory[]> => {
      const { data, error } = await api.GET("/api/v1/settings/categories", {
        params: { query: { scope } },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

function useInvalidateCategories() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["settings", "categories"] }),
      queryClient.invalidateQueries({ queryKey: ["lookups", "categories"] }),
    ]);
}

export function useCreateCategory() {
  const invalidate = useInvalidateCategories();
  return useMutation({
    mutationFn: async (
      body: components["schemas"]["CategoryCreateBody"],
    ): Promise<AdminCategory> => {
      const { data, error } = await api.POST("/api/v1/settings/categories", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useUpdateCategory() {
  const invalidate = useInvalidateCategories();
  return useMutation({
    mutationFn: async (input: {
      id: string;
      body: components["schemas"]["CategoryBody"];
    }): Promise<AdminCategory> => {
      const { data, error } = await api.PUT("/api/v1/settings/categories/{category_id}", {
        params: { path: { category_id: input.id } },
        body: input.body,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useArchiveCategory() {
  const invalidate = useInvalidateCategories();
  return useMutation({
    mutationFn: async (input: { id: string; archive: boolean }): Promise<AdminCategory> => {
      const path = input.archive
        ? "/api/v1/settings/categories/{category_id}/archive"
        : "/api/v1/settings/categories/{category_id}/restore";
      const { data, error } = await api.POST(path, {
        params: { path: { category_id: input.id } },
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

// ---------------------------------------------------------------- mis avisos
export function usePreferences() {
  return useQuery({
    queryKey: ["settings", "preferences"],
    queryFn: async (): Promise<Preferences> => {
      const { data, error } = await api.GET("/api/v1/notifications/preferences");
      if (!data) fail(error);
      return data;
    },
  });
}

export function useSavePreferences() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (muted: NotificationType[]): Promise<Preferences> => {
      const { data, error } = await api.PUT("/api/v1/notifications/preferences", {
        body: { muted },
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: (data) => queryClient.setQueryData(["settings", "preferences"], data),
  });
}
