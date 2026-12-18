import type { Metadata } from "next";

import { PermissionGate } from "@/components/layout/permission-gate";
import { NAV_ITEMS } from "@/components/layout/nav-items";
import { PageHeader } from "@/components/shared/page-header";
import { CalendarPageContent } from "@/features/calendar/components/calendar-page-content";

const item = NAV_ITEMS.find((i) => i.href === "/calendario")!;

export const metadata: Metadata = { title: item.label };

export default function Page() {
  return (
    <PermissionGate anyOf={item.anyOf}>
      <PageHeader title={item.label} description={item.summary} />
      <CalendarPageContent />
    </PermissionGate>
  );
}
