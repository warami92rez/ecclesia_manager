import type { Metadata } from "next";

import { NAV_ITEMS } from "@/components/layout/nav-items";
import { PageHeader } from "@/components/shared/page-header";
import { SettingsPageContent } from "@/features/settings/components/settings-page-content";

const item = NAV_ITEMS.find((i) => i.href === "/configuracion")!;

export const metadata: Metadata = { title: item.label };

export default function Page() {
  return (
    <>
      <PageHeader title={item.label} description={item.summary} />
      <SettingsPageContent />
    </>
  );
}
