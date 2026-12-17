"use client";

import { useDashboardSummary } from "@/features/dashboard/api/use-dashboard-summary";
import { DashboardView, type DashboardState } from "@/features/dashboard/components/dashboard-view";

export function DashboardPanel() {
  const query = useDashboardSummary();
  let state: DashboardState;
  if (query.isPending) state = { kind: "loading" };
  else if (query.isError) state = { kind: "error", retry: () => void query.refetch() };
  else state = { kind: "ready", summary: query.data };
  return <DashboardView state={state} />;
}
