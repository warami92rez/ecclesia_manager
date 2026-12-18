import type { Metadata } from "next";

import { NAV_ITEMS } from "@/components/layout/nav-items";
import { PermissionGate } from "@/components/layout/permission-gate";
import { PageHeader } from "@/components/shared/page-header";
import { FinancePageContent } from "@/features/finance/components/finance-page-content";

const item = NAV_ITEMS.find((i) => i.href === "/finanzas")!;

export const metadata: Metadata = { title: item.label };

export default function Page() {
  return (
    <PermissionGate anyOf={item.anyOf}>
      <PageHeader title={item.label} description={item.summary} />
      <FinancePageContent />
    </PermissionGate>
  );
}
