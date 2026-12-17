import { SessionCard } from "@/features/auth/components/session-card";
import { SystemStatusCard } from "@/features/system/components/system-status-card";

export default function HomePage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col justify-center gap-8 px-6 py-12">
      <header className="space-y-3">
        <div className="bg-accent h-1 w-12 rounded-full" aria-hidden />
        <h1 className="text-primary text-3xl font-bold tracking-tight">IPUC Barrios Unidos</h1>
        <p className="text-muted-foreground">
          Plataforma de gestión eclesial. Fase 2: inicio de sesión y aislamiento entre iglesias. El
          panel, el calendario, las tareas y el resto de módulos llegan en las siguientes fases.
        </p>
      </header>
      <SessionCard />
      <SystemStatusCard />
    </main>
  );
}
