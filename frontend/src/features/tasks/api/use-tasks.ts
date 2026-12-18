"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type Task = components["schemas"]["TaskOut"];
export type TaskBody = components["schemas"]["TaskBody"];
export type TaskPage = components["schemas"]["TaskPage"];
export type TaskBoard = components["schemas"]["TaskBoard"];
export type TaskStatus = Task["status"];
export type TaskPriority = Task["priority"];

const STATUSES: readonly TaskStatus[] = [
  "pending",
  "in_progress",
  "blocked",
  "completed",
  "cancelled",
];

/** Tareas de una columna del tablero (la API omite las columnas vacías en el tipo, no en la práctica). */
export function columnOf(board: TaskBoard, status: TaskStatus): Task[] {
  return board.columns[status] ?? [];
}

export type TaskFilters = {
  status: TaskStatus[];
  assigneeId: string;
  priority: TaskPriority | "";
  categoryId: string;
  projectId: string;
  due: "overdue" | "upcoming" | "none" | "";
  q: string;
};

export const EMPTY_FILTERS: TaskFilters = {
  status: [],
  assigneeId: "",
  priority: "",
  categoryId: "",
  projectId: "",
  due: "",
  q: "",
};

export const PAGE_SIZE = 25;

function fail(error: unknown): never {
  throw error ?? new Error("network");
}

export function useTasks(filters: TaskFilters, page: number) {
  return useQuery({
    queryKey: ["tasks", "list", filters, page],
    placeholderData: keepPreviousData,
    queryFn: async (): Promise<TaskPage> => {
      const { data, error } = await api.GET("/api/v1/tasks", {
        params: {
          query: {
            page,
            page_size: PAGE_SIZE,
            ...(filters.status.length ? { status: filters.status } : {}),
            ...(filters.assigneeId ? { assignee_id: filters.assigneeId } : {}),
            ...(filters.priority ? { priority: filters.priority } : {}),
            ...(filters.categoryId ? { category_id: filters.categoryId } : {}),
            ...(filters.projectId ? { project_id: filters.projectId } : {}),
            ...(filters.due ? { due: filters.due } : {}),
            ...(filters.q.trim() ? { q: filters.q.trim() } : {}),
          },
        },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

export function useTaskBoard(filters: TaskFilters) {
  return useQuery({
    queryKey: ["tasks", "board", filters],
    queryFn: async (): Promise<TaskBoard> => {
      const { data, error } = await api.GET("/api/v1/tasks/board", {
        params: {
          query: {
            ...(filters.assigneeId ? { assignee_id: filters.assigneeId } : {}),
            ...(filters.priority ? { priority: filters.priority } : {}),
            ...(filters.categoryId ? { category_id: filters.categoryId } : {}),
            ...(filters.q.trim() ? { q: filters.q.trim() } : {}),
          },
        },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

function useInvalidateTasks() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["tasks"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      queryClient.invalidateQueries({ queryKey: ["notifications"] }),
    ]);
}

export function useCreateTask() {
  const invalidate = useInvalidateTasks();
  return useMutation({
    mutationFn: async (body: TaskBody): Promise<Task> => {
      const { data, error } = await api.POST("/api/v1/tasks", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useUpdateTask(taskId: string) {
  const invalidate = useInvalidateTasks();
  return useMutation({
    mutationFn: async (body: TaskBody): Promise<Task> => {
      const { data, error } = await api.PUT("/api/v1/tasks/{task_id}", {
        params: { path: { task_id: taskId } },
        body,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

/** Mueve la tarjeta de inmediato en el tablero y revierte si el servidor rechaza el cambio. */
export function moveInBoard(board: TaskBoard, taskId: string, to: TaskStatus): TaskBoard {
  let moved: Task | undefined;
  const columns: TaskBoard["columns"] = {};
  for (const status of STATUSES) {
    const tasks = columnOf(board, status);
    moved ??= tasks.find((t) => t.id === taskId);
    columns[status] = tasks.filter((t) => t.id !== taskId);
  }
  if (!moved) return board;
  columns[to] = [{ ...moved, status: to }, ...(columns[to] ?? [])];
  return { ...board, columns };
}

export function useChangeTaskStatus() {
  const queryClient = useQueryClient();
  const invalidate = useInvalidateTasks();
  return useMutation({
    mutationFn: async ({
      taskId,
      status,
    }: {
      taskId: string;
      status: TaskStatus;
    }): Promise<Task> => {
      const { data, error } = await api.POST("/api/v1/tasks/{task_id}/status", {
        params: { path: { task_id: taskId } },
        body: { status },
      });
      if (!data) fail(error);
      return data;
    },
    onMutate: async ({ taskId, status }) => {
      await queryClient.cancelQueries({ queryKey: ["tasks", "board"] });
      const previous = queryClient.getQueriesData<TaskBoard>({ queryKey: ["tasks", "board"] });
      for (const [key, board] of previous) {
        if (board) queryClient.setQueryData(key, moveInBoard(board, taskId, status));
      }
      return { previous };
    },
    onError: (_error, _vars, context) => {
      for (const [key, board] of context?.previous ?? []) queryClient.setQueryData(key, board);
    },
    onSettled: invalidate,
  });
}
