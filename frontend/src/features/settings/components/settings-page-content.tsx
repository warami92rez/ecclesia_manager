"use client";

import { useMe } from "@/components/layout/session-context";
import { Tabs, type TabItem } from "@/components/shared/tabs";
import { CategoriesPanel } from "@/features/settings/components/categories-panel";
import { ChurchPanel } from "@/features/settings/components/church-panel";
import { PeoplePanel } from "@/features/settings/components/people-panel";
import { PreferencesPanel } from "@/features/settings/components/preferences-panel";
import { useState } from "react";

/** «Mis avisos» es para cualquier persona; el resto es administración de la iglesia. */
export function SettingsPageContent() {
  const me = useMe();
  const tabs: TabItem[] = [
    { id: "avisos", label: "Mis avisos" },
    ...(me.permissions.includes("settings:write")
      ? [
          { id: "iglesia", label: "Iglesia" },
          { id: "categorias", label: "Categorías" },
        ]
      : []),
    ...(me.permissions.includes("users:manage") ? [{ id: "personas", label: "Personas" }] : []),
  ];
  const [active, setActive] = useState("avisos");
  return (
    <Tabs label="Secciones de configuración" tabs={tabs} active={active} onChange={setActive}>
      {active === "avisos" && <PreferencesPanel />}
      {active === "iglesia" && <ChurchPanel />}
      {active === "categorias" && <CategoriesPanel />}
      {active === "personas" && <PeoplePanel />}
    </Tabs>
  );
}
