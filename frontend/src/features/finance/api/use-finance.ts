"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { PaymentInput } from "@/features/finance/components/payments-panel";
import type { PaymentStatus } from "@/features/finance/schemas";
import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type Obligation = components["schemas"]["ObligationOut"];
export type ObligationDetail = components["schemas"]["ObligationDetail"];
export type ObligationBody = components["schemas"]["ObligationBody"];
export type ObligationPage = components["schemas"]["ObligationPage"];
export type FinanceSummary = components["schemas"]["FinanceSummary"];

export type ObligationFilters = { status: PaymentStatus | ""; projectId: string; q: string };
export const EMPTY_FILTERS: ObligationFilters = { status: "", projectId: "", q: "" };
export const PAGE_SIZE = 25;

function fail(error: unknown): never {
  throw error ?? new Error("network");
}

export function useObligations(filters: ObligationFilters, page: number) {
  return useQuery({
    queryKey: ["finance", "obligations", filters, page],
    placeholderData: keepPreviousData,
    queryFn: async (): Promise<ObligationPage> => {
      const { data, error } = await api.GET("/api/v1/finance/obligations", {
        params: {
          query: {
            page,
            page_size: PAGE_SIZE,
            ...(filters.status ? { payment_status: [filters.status] } : {}),
            ...(filters.projectId ? { project_id: filters.projectId } : {}),
            ...(filters.q.trim() ? { q: filters.q.trim() } : {}),
          },
        },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

export function useObligation(id: string | null) {
  return useQuery({
    queryKey: ["finance", "obligation", id],
    enabled: id !== null,
    queryFn: async (): Promise<ObligationDetail> => {
      const { data, error } = await api.GET("/api/v1/finance/obligations/{obligation_id}", {
        params: { path: { obligation_id: id ?? "" } },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

export function useFinanceSummary() {
  return useQuery({
    queryKey: ["finance", "summary"],
    queryFn: async (): Promise<FinanceSummary> => {
      const { data, error } = await api.GET("/api/v1/finance/summary");
      if (!data) fail(error);
      return data;
    },
  });
}

function useInvalidateFinance() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["finance"] }),
      queryClient.invalidateQueries({ queryKey: ["projects"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
    ]);
}

export function useCreateObligation() {
  const invalidate = useInvalidateFinance();
  return useMutation({
    mutationFn: async (body: ObligationBody): Promise<ObligationDetail> => {
      const { data, error } = await api.POST("/api/v1/finance/obligations", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useUpdateObligation(id: string) {
  const invalidate = useInvalidateFinance();
  return useMutation({
    mutationFn: async (body: ObligationBody): Promise<ObligationDetail> => {
      const { data, error } = await api.PUT("/api/v1/finance/obligations/{obligation_id}", {
        params: { path: { obligation_id: id } },
        body,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useCancelObligation(id: string) {
  const invalidate = useInvalidateFinance();
  return useMutation({
    mutationFn: async (): Promise<ObligationDetail> => {
      const { data, error } = await api.POST("/api/v1/finance/obligations/{obligation_id}/cancel", {
        params: { path: { obligation_id: id } },
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useRegisterObligationPayment(id: string) {
  const invalidate = useInvalidateFinance();
  return useMutation({
    mutationFn: async (body: PaymentInput): Promise<ObligationDetail> => {
      const { data, error } = await api.POST(
        "/api/v1/finance/obligations/{obligation_id}/payments",
        {
          params: { path: { obligation_id: id } },
          body,
        },
      );
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useVoidObligationPayment(id: string) {
  const invalidate = useInvalidateFinance();
  return useMutation({
    mutationFn: async (input: { paymentId: string; reason: string }): Promise<ObligationDetail> => {
      const { data, error } = await api.POST(
        "/api/v1/finance/obligations/{obligation_id}/payments/{payment_id}/void",
        {
          params: { path: { obligation_id: id, payment_id: input.paymentId } },
          body: { reason: input.reason },
        },
      );
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}
