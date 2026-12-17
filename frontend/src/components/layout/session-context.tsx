"use client";

import { createContext, useContext } from "react";

import type { Me } from "@/features/auth/api/use-session";

const MeContext = createContext<Me | null>(null);

export const MeProvider = MeContext.Provider;

/** Sesión autenticada. Solo existe dentro del `AppShell`, que ya garantizó que hay sesión e iglesia activa. */
export function useMe(): Me {
  const me = useContext(MeContext);
  if (!me) throw new Error("useMe debe usarse dentro de <AppShell>");
  return me;
}
