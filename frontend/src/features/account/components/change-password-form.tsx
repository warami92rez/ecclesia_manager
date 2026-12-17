"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { FormField } from "@/components/shared/form-field";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useChangePassword } from "@/features/account/api/use-account";
import { problemMessage } from "@/features/auth/problem";
import {
  changePasswordSchema,
  MIN_PASSWORD_LENGTH,
  type ChangePasswordValues,
} from "@/features/auth/schemas";
import { notifySuccess } from "@/services/notify";

export function ChangePasswordForm() {
  const change = useChangePassword();
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ChangePasswordValues>({ resolver: zodResolver(changePasswordSchema) });

  const onSubmit = handleSubmit((values) => {
    change.mutate(
      { current_password: values.currentPassword, new_password: values.newPassword },
      {
        onSuccess: () => {
          reset();
          notifySuccess("Contraseña actualizada. Se cerraron sus otras sesiones.");
        },
      },
    );
  });

  return (
    <form
      onSubmit={onSubmit}
      noValidate
      className="max-w-md space-y-4"
      aria-label="Cambiar contraseña"
    >
      {change.isError && <Alert variant="destructive">{problemMessage(change.error)}</Alert>}
      <FormField label="Contraseña actual" error={errors.currentPassword?.message}>
        {(c) => (
          <Input
            type="password"
            autoComplete="current-password"
            {...c}
            {...register("currentPassword")}
          />
        )}
      </FormField>
      <FormField
        label="Nueva contraseña"
        hint={`Mínimo ${MIN_PASSWORD_LENGTH} caracteres. Al cambiarla se cerrarán sus otras sesiones.`}
        error={errors.newPassword?.message}
      >
        {(c) => (
          <Input type="password" autoComplete="new-password" {...c} {...register("newPassword")} />
        )}
      </FormField>
      <FormField label="Repita la nueva contraseña" error={errors.confirmPassword?.message}>
        {(c) => (
          <Input
            type="password"
            autoComplete="new-password"
            {...c}
            {...register("confirmPassword")}
          />
        )}
      </FormField>
      <Button type="submit" disabled={change.isPending}>
        {change.isPending ? "Guardando…" : "Cambiar contraseña"}
      </Button>
    </form>
  );
}
