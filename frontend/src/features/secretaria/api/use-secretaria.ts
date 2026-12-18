"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { PaymentInput } from "@/features/finance/components/payments-panel";
import type { PaymentStatus } from "@/features/finance/schemas";
import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type Bill = components["schemas"]["BillOut"];
export type BillDetail = components["schemas"]["BillDetail"];
export type BillBody = components["schemas"]["BillBody"];
export type BillUpdateBody = components["schemas"]["BillUpdateBody"];
export type BillPage = components["schemas"]["BillPage"];
export type RecurringBill = components["schemas"]["RecurringBillOut"];
export type RecurringBillBody = components["schemas"]["RecurringBillBody"];
export type SeriesStatus = RecurringBill["status"];

export type BillFilters = { status: PaymentStatus | ""; categoryId: string; q: string };
export const EMPTY_FILTERS: BillFilters = { status: "", categoryId: "", q: "" };
export const PAGE_SIZE = 25;

function fail(error: unknown): never {
  throw error ?? new Error("network");
}

export function useBills(filters: BillFilters, page: number) {
  return useQuery({
    queryKey: ["secretaria", "bills", filters, page],
    placeholderData: keepPreviousData,
    queryFn: async (): Promise<BillPage> => {
      const { data, error } = await api.GET("/api/v1/secretaria/bills", {
        params: {
          query: {
            page,
            page_size: PAGE_SIZE,
            ...(filters.status ? { payment_status: [filters.status] } : {}),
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

export function useBill(id: string | null) {
  return useQuery({
    queryKey: ["secretaria", "bill", id],
    enabled: id !== null,
    queryFn: async (): Promise<BillDetail> => {
      const { data, error } = await api.GET("/api/v1/secretaria/bills/{bill_id}", {
        params: { path: { bill_id: id ?? "" } },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

export function useRecurringBills() {
  return useQuery({
    queryKey: ["secretaria", "series"],
    queryFn: async (): Promise<RecurringBill[]> => {
      const { data, error } = await api.GET("/api/v1/secretaria/recurring-bills");
      if (!data) fail(error);
      return data;
    },
  });
}

function useInvalidateSecretaria() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["secretaria"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
    ]);
}

export function useCreateBill() {
  const invalidate = useInvalidateSecretaria();
  return useMutation({
    mutationFn: async (body: BillBody): Promise<BillDetail> => {
      const { data, error } = await api.POST("/api/v1/secretaria/bills", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useUpdateBill(id: string) {
  const invalidate = useInvalidateSecretaria();
  return useMutation({
    mutationFn: async (body: BillUpdateBody): Promise<BillDetail> => {
      const { data, error } = await api.PUT("/api/v1/secretaria/bills/{bill_id}", {
        params: { path: { bill_id: id } },
        body,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useCancelBill(id: string) {
  const invalidate = useInvalidateSecretaria();
  return useMutation({
    mutationFn: async (): Promise<BillDetail> => {
      const { data, error } = await api.POST("/api/v1/secretaria/bills/{bill_id}/cancel", {
        params: { path: { bill_id: id } },
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useRegisterBillPayment(id: string) {
  const invalidate = useInvalidateSecretaria();
  return useMutation({
    mutationFn: async (body: PaymentInput): Promise<BillDetail> => {
      const { data, error } = await api.POST("/api/v1/secretaria/bills/{bill_id}/payments", {
        params: { path: { bill_id: id } },
        body,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useVoidBillPayment(id: string) {
  const invalidate = useInvalidateSecretaria();
  return useMutation({
    mutationFn: async (input: { paymentId: string; reason: string }): Promise<BillDetail> => {
      const { data, error } = await api.POST(
        "/api/v1/secretaria/bills/{bill_id}/payments/{payment_id}/void",
        {
          params: { path: { bill_id: id, payment_id: input.paymentId } },
          body: { reason: input.reason },
        },
      );
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useCreateSeries() {
  const invalidate = useInvalidateSecretaria();
  return useMutation({
    mutationFn: async (body: RecurringBillBody): Promise<RecurringBill> => {
      const { data, error } = await api.POST("/api/v1/secretaria/recurring-bills", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useUpdateSeries(id: string) {
  const invalidate = useInvalidateSecretaria();
  return useMutation({
    mutationFn: async (body: RecurringBillBody): Promise<RecurringBill> => {
      const { data, error } = await api.PUT("/api/v1/secretaria/recurring-bills/{series_id}", {
        params: { path: { series_id: id } },
        body,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useSetSeriesStatus() {
  const invalidate = useInvalidateSecretaria();
  return useMutation({
    mutationFn: async (input: { id: string; status: SeriesStatus }): Promise<RecurringBill> => {
      const { data, error } = await api.POST(
        "/api/v1/secretaria/recurring-bills/{series_id}/status",
        { params: { path: { series_id: input.id } }, body: { status: input.status } },
      );
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}
