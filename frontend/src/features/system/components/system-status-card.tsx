"use client";

import { useSystemStatus } from "@/features/system/api/use-system-status";
import {
  SystemStatusView,
  type SystemStatusState,
} from "@/features/system/components/system-status-view";

export function SystemStatusCard() {
  const query = useSystemStatus();
  let state: SystemStatusState;
  if (query.isPending) state = { kind: "loading" };
  else if (query.isError) state = { kind: "error" };
  else state = { kind: "ready", ...query.data };
  return <SystemStatusView state={state} />;
}
