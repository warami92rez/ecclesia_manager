import type { Metadata } from "next";

import { PermissionGate } from "@/components/layout/permission-gate";
import { PageHeader } from "@/components/shared/page-header";
import { DashboardPanel } from "@/features/dashboard/components/dashboard-panel";

export const metadata: Metadata = { title: "Inicio" };

export default function HomePage() {
  return (
    <PermissionGate anyOf={["dashboard:read"]}>
      <PageHeader title="Inicio" description="Resumen de lo que requiere atención en su iglesia." />
      <DashboardPanel />
    </PermissionGate>
  );
}
