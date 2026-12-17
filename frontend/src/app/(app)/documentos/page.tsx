import type { Metadata } from "next";

import { ModulePage } from "@/components/layout/module-page";
import { NAV_ITEMS } from "@/components/layout/nav-items";

export const metadata: Metadata = { title: NAV_ITEMS.find((i) => i.href === "/documentos")?.label };

export default function Page() {
  return <ModulePage href="/documentos" />;
}
