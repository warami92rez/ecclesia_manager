import type { Metadata } from "next";

import { AccountPageContent } from "@/features/account/components/account-page-content";

export const metadata: Metadata = { title: "Mi cuenta" };

export default function AccountPage() {
  return <AccountPageContent />;
}
