"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Copy } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { DataTable, type Column } from "@/components/shared/data-table";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DateText } from "@/components/shared/date-text";
import { FormField } from "@/components/shared/form-field";
import { StatusBadge } from "@/components/shared/status-badge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { problemMessage } from "@/features/auth/problem";
import { roleLabel } from "@/features/auth/roles";
import { useTimeZone } from "@/features/lookups/api/use-lookups";
import {
  useChangeRole,
  useInvite,
  useIssueResetLink,
  usePeople,
  useSetActive,
  type Person,
  type RoleName,
} from "@/features/settings/api/use-settings";
import {
  inviteFormSchema,
  ROLE_ORDER,
  toInviteBody,
  type InviteFormValues,
} from "@/features/settings/schemas";
import { notifyApiError, notifySuccess } from "@/services/notify";

type LinkShown = { name: string; path: string; expiresAt: string; invited: boolean };

export function PeoplePanel() {
  const timeZone = useTimeZone();
  const people = usePeople();
  const setActive = useSetActive();
  const changeRole = useChangeRole();
  const reset = useIssueResetLink();
  const [inviting, setInviting] = useState(false);
  const [link, setLink] = useState<LinkShown | null>(null);
  const [deactivating, setDeactivating] = useState<Person | null>(null);

  const columns: Column<Person>[] = [
    {
      id: "name",
      header: "Persona",
      cell: (p) => (
        <span>
          <span className="font-medium">{p.full_name}</span>
          {p.is_you && <span className="text-muted-foreground"> (usted)</span>}
          <span className="text-muted-foreground block text-xs">{p.email}</span>
        </span>
      ),
    },
    {
      id: "role",
      header: "Rol",
      cell: (p) => (
        <Select
          aria-label={`Rol de ${p.full_name}`}
          value={p.role}
          disabled={changeRole.isPending || p.status === "revoked"}
          onChange={(e) =>
            changeRole.mutate(
              { membershipId: p.id, role: e.target.value as RoleName },
              {
                onSuccess: () => notifySuccess("Rol actualizado."),
                onError: notifyApiError,
              },
            )
          }
        >
          {ROLE_ORDER.map((r) => (
            <option key={r} value={r}>
              {roleLabel(r)}
            </option>
          ))}
        </Select>
      ),
    },
    {
      id: "status",
      header: "Acceso",
      cell: (p) => (
        <span className="flex flex-col gap-1">
          <StatusBadge tone={p.status === "active" ? "success" : "neutral"}>
            {p.status === "active" ? "Con acceso" : "Sin acceso"}
          </StatusBadge>
          <span className="text-muted-foreground text-xs">
            {p.last_login_at ? (
              <>
                Último ingreso: <DateText value={p.last_login_at} timeZone={timeZone} withTime />
              </>
            ) : (
              "Aún no ha ingresado"
            )}
          </span>
        </span>
      ),
    },
    {
      id: "actions",
      header: "Acciones",
      cell: (p) => (
        <span className="flex flex-wrap gap-2">
          {p.status === "active" && !p.is_you && (
            <Button
              variant="outline"
              size="sm"
              disabled={reset.isPending}
              aria-label={`Enlace de acceso para ${p.full_name}`}
              onClick={() =>
                reset.mutate(p.user_id, {
                  onSuccess: (r) =>
                    setLink({
                      name: p.full_name,
                      path: r.reset_path,
                      expiresAt: r.expires_at,
                      invited: false,
                    }),
                  onError: notifyApiError,
                })
              }
            >
              Enlace de acceso
            </Button>
          )}
          {!p.is_you &&
            (p.status === "active" ? (
              <Button
                variant="outline"
                size="sm"
                aria-label={`Quitar acceso a ${p.full_name}`}
                onClick={() => setDeactivating(p)}
              >
                Quitar acceso
              </Button>
            ) : (
              <Button
                variant="outline"
                size="sm"
                disabled={setActive.isPending}
                aria-label={`Devolver acceso a ${p.full_name}`}
                onClick={() =>
                  setActive.mutate(
                    { membershipId: p.id, active: true },
                    {
                      onSuccess: () => notifySuccess("Acceso restituido."),
                      onError: notifyApiError,
                    },
                  )
                }
              >
                Devolver acceso
              </Button>
            ))}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-muted-foreground max-w-2xl text-sm">
          No se envían correos: al invitar a alguien se genera un enlace de un solo uso que usted le
          entrega en persona o por un canal privado. Con ese enlace la persona elige su contraseña.
        </p>
        <Button onClick={() => setInviting(true)}>Invitar persona</Button>
      </div>
      {people.isError && <Alert variant="destructive">{problemMessage(people.error)}</Alert>}
      {people.isPending && (
        <p role="status" className="text-muted-foreground text-sm">
          Cargando las personas…
        </p>
      )}
      {people.data && (
        <DataTable
          caption="Personas con acceso a la iglesia"
          columns={columns}
          rows={people.data}
          getRowId={(p) => p.id}
          emptyTitle="No hay personas"
          emptyDescription="Invite a la primera con «Invitar persona»."
        />
      )}

      <Dialog open={inviting} onOpenChange={(open) => !open && setInviting(false)}>
        <DialogContent>
          <DialogTitle className="text-lg font-semibold">Invitar persona</DialogTitle>
          <DialogDescription className="sr-only">
            Datos de la persona y rol que tendrá
          </DialogDescription>
          <InviteForm
            onDone={(result) => {
              setInviting(false);
              if (result) setLink({ ...result, invited: true });
            }}
          />
        </DialogContent>
      </Dialog>

      <Dialog open={link !== null} onOpenChange={(open) => !open && setLink(null)}>
        <DialogContent>
          <DialogTitle className="text-lg font-semibold">Enlace de un solo uso</DialogTitle>
          <DialogDescription>
            {link?.invited ? "Acceso creado para " : "Enlace para "}
            <strong>{link?.name}</strong>. Cópielo ahora: por seguridad no se vuelve a mostrar.
          </DialogDescription>
          {link && <LinkBox link={link} timeZone={timeZone} />}
          <div className="flex justify-end">
            <Button onClick={() => setLink(null)}>Listo</Button>
          </div>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={deactivating !== null}
        onOpenChange={(open) => !open && setDeactivating(null)}
        title="¿Quitar el acceso?"
        description={`${deactivating?.full_name ?? "La persona"} dejará de poder entrar y sus sesiones se cierran. Sus registros se conservan y puede devolverle el acceso cuando quiera.`}
        confirmLabel="Quitar acceso"
        destructive
        busy={setActive.isPending}
        onConfirm={() =>
          deactivating &&
          setActive.mutate(
            { membershipId: deactivating.id, active: false },
            {
              onSuccess: () => {
                notifySuccess("Acceso retirado.");
                setDeactivating(null);
              },
              onError: (error) => {
                notifyApiError(error);
                setDeactivating(null);
              },
            },
          )
        }
      />
    </div>
  );
}

function LinkBox({ link, timeZone }: { link: LinkShown; timeZone: string }) {
  const url = typeof window === "undefined" ? link.path : `${window.location.origin}${link.path}`;
  const [copied, setCopied] = useState(false);
  return (
    <div className="space-y-3">
      <label className="block space-y-1 text-sm">
        <span className="font-medium">Enlace</span>
        <Input readOnly value={url} onFocus={(e) => e.currentTarget.select()} />
      </label>
      <p className="text-muted-foreground text-sm">
        Vence <DateText value={link.expiresAt} timeZone={timeZone} withTime /> y solo sirve una vez.
      </p>
      <Button
        variant="outline"
        size="sm"
        onClick={() => {
          void navigator.clipboard?.writeText(url).then(() => setCopied(true));
        }}
      >
        <Copy className="size-4" aria-hidden />
        {copied ? "Copiado" : "Copiar enlace"}
      </Button>
    </div>
  );
}

function InviteForm({
  onDone,
}: {
  onDone: (result?: { name: string; path: string; expiresAt: string }) => void;
}) {
  const invite = useInvite();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<InviteFormValues>({
    resolver: zodResolver(inviteFormSchema),
    defaultValues: { fullName: "", email: "", role: "viewer" },
  });

  const onSubmit = handleSubmit((values) =>
    invite.mutate(toInviteBody(values), {
      onSuccess: (r) =>
        onDone({ name: r.user.full_name, path: r.reset_path, expiresAt: r.expires_at }),
    }),
  );

  return (
    <form
      onSubmit={onSubmit}
      noValidate
      className="mt-4 space-y-4"
      aria-label="Datos de la persona invitada"
    >
      {invite.isError && <Alert variant="destructive">{problemMessage(invite.error)}</Alert>}
      <FormField label="Nombre completo" error={errors.fullName?.message}>
        {(c) => <Input maxLength={160} autoComplete="off" {...c} {...register("fullName")} />}
      </FormField>
      <FormField
        label="Correo"
        hint="Es su usuario para ingresar. No se le envía ningún mensaje."
        error={errors.email?.message}
      >
        {(c) => <Input type="email" autoComplete="off" {...c} {...register("email")} />}
      </FormField>
      <FormField label="Rol" error={errors.role?.message}>
        {(c) => (
          <Select {...c} {...register("role")}>
            {ROLE_ORDER.map((r) => (
              <option key={r} value={r}>
                {roleLabel(r)}
              </option>
            ))}
          </Select>
        )}
      </FormField>
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button
          type="button"
          variant="outline"
          onClick={() => onDone()}
          disabled={invite.isPending}
        >
          Cancelar
        </Button>
        <Button type="submit" disabled={invite.isPending}>
          {invite.isPending ? "Creando…" : "Crear acceso"}
        </Button>
      </div>
    </form>
  );
}
