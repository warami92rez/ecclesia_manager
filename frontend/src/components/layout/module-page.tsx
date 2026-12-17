import { Hammer } from "lucide-react";

import { PermissionGate } from "@/components/layout/permission-gate";
import { NAV_ITEMS } from "@/components/layout/nav-items";
import { EmptyState } from "@/components/shared/empty-state";
import { PageHeader } from "@/components/shared/page-header";
import { Card, CardContent } from "@/components/ui/card";

/** Página de un módulo que aún no existe: informa con honestidad, sin datos de ejemplo. */
export function ModulePage({ href }: { href: string }) {
  const item = NAV_ITEMS.find((i) => i.href === href);
  if (!item) throw new Error(`Ruta sin ítem de navegación: ${href}`);
  return (
    <PermissionGate anyOf={item.anyOf}>
      <PageHeader title={item.label} description={item.summary} />
      <Card>
        <CardContent className="pt-6">
          <EmptyState
            icon={Hammer}
            title="Este módulo estará disponible próximamente"
            description="Todavía no hay información que mostrar aquí."
          />
        </CardContent>
      </Card>
    </PermissionGate>
  );
}
