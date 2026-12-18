"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type Project = components["schemas"]["ProjectOut"];
export type ProjectDetail = components["schemas"]["ProjectDetail"];
export type ProjectBody = components["schemas"]["ProjectBody"];
export type ProjectPage = components["schemas"]["ProjectPage"];
export type ProjectStatus = Project["status"];

export type ProjectFilters = { status: ProjectStatus | ""; q: string; includeArchived: boolean };
export const EMPTY_FILTERS: ProjectFilters = { status: "", q: "", includeArchived: false };
export const PAGE_SIZE = 25;

function fail(error: unknown): never {
  throw error ?? new Error("network");
}

export function useProjects(filters: ProjectFilters, page: number) {
  return useQuery({
    queryKey: ["projects", "list", filters, page],
    placeholderData: keepPreviousData,
    queryFn: async (): Promise<ProjectPage> => {
      const { data, error } = await api.GET("/api/v1/projects", {
        params: {
          query: {
            page,
            page_size: PAGE_SIZE,
            ...(filters.status ? { status: [filters.status] } : {}),
            ...(filters.q.trim() ? { q: filters.q.trim() } : {}),
            ...(filters.includeArchived ? { include_archived: true } : {}),
          },
        },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

/** Proyectos vigentes (no archivados ni cerrados) para elegir en formularios de tareas y obligaciones. */
export function useProjectOptions(enabled = true) {
  return useQuery({
    queryKey: ["projects", "options"],
    enabled,
    staleTime: 60_000,
    queryFn: async (): Promise<Project[]> => {
      const { data, error } = await api.GET("/api/v1/projects", {
        params: { query: { page_size: 100, status: ["planned", "active", "on_hold"] } },
      });
      if (!data) fail(error);
      return data.items;
    },
  });
}

export function useProject(id: string | null) {
  return useQuery({
    queryKey: ["projects", "detail", id],
    enabled: id !== null,
    queryFn: async (): Promise<ProjectDetail> => {
      const { data, error } = await api.GET("/api/v1/projects/{project_id}", {
        params: { path: { project_id: id ?? "" } },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

function useInvalidateProjects() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["projects"] }),
      queryClient.invalidateQueries({ queryKey: ["tasks"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
    ]);
}

export function useCreateProject() {
  const invalidate = useInvalidateProjects();
  return useMutation({
    mutationFn: async (body: ProjectBody): Promise<ProjectDetail> => {
      const { data, error } = await api.POST("/api/v1/projects", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useUpdateProject(id: string) {
  const invalidate = useInvalidateProjects();
  return useMutation({
    mutationFn: async (body: ProjectBody): Promise<ProjectDetail> => {
      const { data, error } = await api.PUT("/api/v1/projects/{project_id}", {
        params: { path: { project_id: id } },
        body,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function usePostProjectUpdate(id: string) {
  const invalidate = useInvalidateProjects();
  return useMutation({
    mutationFn: async (input: {
      body: string;
      status: ProjectStatus | null;
    }): Promise<ProjectDetail> => {
      const { data, error } = await api.POST("/api/v1/projects/{project_id}/updates", {
        params: { path: { project_id: id } },
        body: { body: input.body, status: input.status },
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useArchiveProject(id: string) {
  const invalidate = useInvalidateProjects();
  return useMutation({
    mutationFn: async (archive: boolean): Promise<ProjectDetail> => {
      const path = archive
        ? "/api/v1/projects/{project_id}/archive"
        : "/api/v1/projects/{project_id}/restore";
      const { data, error } = await api.POST(path, { params: { path: { project_id: id } } });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}
