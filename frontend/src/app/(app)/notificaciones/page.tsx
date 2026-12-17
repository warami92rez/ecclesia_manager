import { Bell } from "lucide-react";
import type { Metadata } from "next";

import { EmptyState } from "@/components/shared/empty-state";
import { PageHeader } from "@/components/shared/page-header";
import { Card, CardContent } from "@/components/ui/card";

export const metadata: Metadata = { title: "Notificaciones" };

export default function NotificationsPage() {
  return (
    <>
      <PageHeader title="Notificaciones" description="Avisos y recordatorios para usted." />
      <Card>
        <CardContent className="pt-6">
          <EmptyState
            icon={Bell}
            title="La bandeja de notificaciones estará disponible próximamente"
            description="Todavía no se generan avisos."
          />
        </CardContent>
      </Card>
    </>
  );
}
