"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/services/api-client";
import type { components } from "@/types/api";

export type MeetingSummary = components["schemas"]["MeetingSummary"];
export type MeetingDetail = components["schemas"]["MeetingDetail"];
export type MeetingBody = components["schemas"]["MeetingBody"];
export type MeetingPage = components["schemas"]["MeetingPage"];
export type MeetingStatus = MeetingSummary["status"];
export type Agreement = components["schemas"]["AgreementOut"];
export type AgreementDetail = components["schemas"]["AgreementDetail"];
export type AgreementBody = components["schemas"]["AgreementBody"];
export type AgreementPage = components["schemas"]["AgreementPage"];
export type AgreementStatus = Agreement["status"];
export type ConvertBody = components["schemas"]["AgreementConvertBody"];

export const PAGE_SIZE = 25;

function fail(error: unknown): never {
  throw error ?? new Error("network");
}

export type MeetingFilters = { status: MeetingStatus | ""; q: string };
export const EMPTY_MEETING_FILTERS: MeetingFilters = { status: "", q: "" };

export function useMeetings(filters: MeetingFilters, page: number) {
  return useQuery({
    queryKey: ["meetings", "list", filters, page],
    placeholderData: keepPreviousData,
    queryFn: async (): Promise<MeetingPage> => {
      const { data, error } = await api.GET("/api/v1/meetings", {
        params: {
          query: {
            page,
            page_size: PAGE_SIZE,
            ...(filters.status ? { status: filters.status } : {}),
            ...(filters.q.trim() ? { q: filters.q.trim() } : {}),
          },
        },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

export function useMeeting(id: string | null) {
  return useQuery({
    queryKey: ["meetings", "detail", id],
    enabled: id !== null,
    queryFn: async (): Promise<MeetingDetail> => {
      const { data, error } = await api.GET("/api/v1/meetings/{meeting_id}", {
        params: { path: { meeting_id: id ?? "" } },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

export type AgreementFilters = { status: AgreementStatus | ""; overdue: boolean; q: string };
export const EMPTY_AGREEMENT_FILTERS: AgreementFilters = { status: "", overdue: false, q: "" };

export function useAgreements(filters: AgreementFilters, page: number) {
  return useQuery({
    queryKey: ["meetings", "agreements", filters, page],
    placeholderData: keepPreviousData,
    queryFn: async (): Promise<AgreementPage> => {
      const { data, error } = await api.GET("/api/v1/agreements", {
        params: {
          query: {
            page,
            page_size: PAGE_SIZE,
            ...(filters.status ? { status: [filters.status] } : {}),
            ...(filters.overdue ? { overdue: true } : {}),
            ...(filters.q.trim() ? { q: filters.q.trim() } : {}),
          },
        },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

export function useAgreement(id: string | null) {
  return useQuery({
    queryKey: ["meetings", "agreement", id],
    enabled: id !== null,
    queryFn: async (): Promise<AgreementDetail> => {
      const { data, error } = await api.GET("/api/v1/agreements/{agreement_id}", {
        params: { path: { agreement_id: id ?? "" } },
      });
      if (!data) fail(error);
      return data;
    },
  });
}

function useInvalidate() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["meetings"] }),
      queryClient.invalidateQueries({ queryKey: ["tasks"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
    ]);
}

export function useSaveMeeting(id?: string) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (body: MeetingBody): Promise<MeetingDetail> => {
      const { data, error } = id
        ? await api.PUT("/api/v1/meetings/{meeting_id}", {
            params: { path: { meeting_id: id } },
            body,
          })
        : await api.POST("/api/v1/meetings", { body });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useApproveMeeting(id: string) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (approve: boolean): Promise<MeetingDetail> => {
      const path = approve
        ? "/api/v1/meetings/{meeting_id}/approve"
        : "/api/v1/meetings/{meeting_id}/reopen";
      const { data, error } = await api.POST(path, { params: { path: { meeting_id: id } } });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useAddAgreement(meetingId: string) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (body: AgreementBody): Promise<AgreementDetail> => {
      const { data, error } = await api.POST("/api/v1/meetings/{meeting_id}/agreements", {
        params: { path: { meeting_id: meetingId } },
        body,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useUpdateAgreement(id: string) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (body: AgreementBody): Promise<AgreementDetail> => {
      const { data, error } = await api.PUT("/api/v1/agreements/{agreement_id}", {
        params: { path: { agreement_id: id } },
        body,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function usePostAgreementUpdate(id: string) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (input: {
      body: string;
      status: AgreementStatus | null;
    }): Promise<AgreementDetail> => {
      const { data, error } = await api.POST("/api/v1/agreements/{agreement_id}/updates", {
        params: { path: { agreement_id: id } },
        body: input,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}

export function useConvertAgreement(id: string) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (body: ConvertBody): Promise<AgreementDetail> => {
      const { data, error } = await api.POST("/api/v1/agreements/{agreement_id}/task", {
        params: { path: { agreement_id: id } },
        body,
      });
      if (!data) fail(error);
      return data;
    },
    onSuccess: invalidate,
  });
}
