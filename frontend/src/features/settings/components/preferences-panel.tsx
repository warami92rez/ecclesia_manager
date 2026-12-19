"use client";

import { Alert } from "@/components/ui/alert";
import { problemMessage } from "@/features/auth/problem";
import {
  usePreferences,
  useSavePreferences,
  type NotificationType,
} from "@/features/settings/api/use-settings";
import { NOTIFICATION_LABEL } from "@/features/settings/schemas";
import { notifyApiError } from "@/services/notify";

export function PreferencesPanel() {
  const prefs = usePreferences();
  const save = useSavePreferences();
  if (prefs.isPending) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Cargando sus preferencias…
      </p>
    );
  }
  if (prefs.isError) return <Alert variant="destructive">{problemMessage(prefs.error)}</Alert>;
  const muted = new Set(prefs.data.items.filter((i) => i.muted).map((i) => i.type));

  const toggle = (type: NotificationType, receive: boolean) => {
    const next = new Set(muted);
    if (receive) next.delete(type);
    else next.add(type);
    save.mutate([...next], { onError: notifyApiError });
  };

  return (
    <div className="max-w-2xl space-y-4">
      <p className="text-muted-foreground text-sm">
        Elija qué avisos quiere recibir en su bandeja. Por ahora la bandeja es el único canal: no se
        envían correos ni mensajes.
      </p>
      <fieldset className="space-y-3" disabled={save.isPending}>
        <legend className="sr-only">Avisos que recibo en la bandeja</legend>
        {prefs.data.items.map((item) => (
          <label key={item.type} className="flex items-center gap-3 text-sm">
            <input
              type="checkbox"
              className="size-4"
              checked={!item.muted}
              onChange={(e) => toggle(item.type, e.target.checked)}
            />
            {NOTIFICATION_LABEL[item.type]}
          </label>
        ))}
      </fieldset>
      {prefs.data.items.length === 0 && (
        <p className="text-muted-foreground text-sm">Su rol no recibe avisos configurables.</p>
      )}
    </div>
  );
}
