import type { Metadata } from "next";

import { PageHeader } from "@/components/shared/page-header";
import { NotificationsPageContent } from "@/features/notifications/components/notifications-page-content";

export const metadata: Metadata = { title: "Notificaciones" };

export default function NotificationsPage() {
  return (
    <>
      <PageHeader title="Notificaciones" description="Avisos y recordatorios para usted." />
      <NotificationsPageContent />
    </>
  );
}
