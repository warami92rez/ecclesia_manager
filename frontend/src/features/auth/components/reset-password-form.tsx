"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useResetPassword } from "@/features/auth/api/use-auth-actions";
import { problemMessage } from "@/features/auth/problem";
import { resetPasswordSchema, type ResetPasswordValues } from "@/features/auth/schemas";

export function ResetPasswordForm() {
  // El token se lee una vez y se retira de la barra de direcciones: no queda en el historial ni se copia por error.
  const params = useSearchParams();
  const [token] = useState(() => params.get("token"));
  const reset = useResetPassword();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ResetPasswordValues>({ resolver: zodResolver(resetPasswordSchema) });

  useEffect(() => {
    if (window.location.search.includes("token=")) {
      window.history.replaceState(null, "", window.location.pathname);
    }
  }, []);

  if (!token) {
    return (
      <Alert variant="destructive">
        Este enlace no es válido. Pida a la persona administradora de su iglesia uno nuevo.
      </Alert>
    );
  }

  if (reset.isSuccess) {
    return (
      <div className="space-y-4">
        <Alert variant="success">
          Su contraseña fue cambiada. Las sesiones anteriores se cerraron.
        </Alert>
        <Button asChild className="w-full">
          <Link href="/login">Ir a iniciar sesión</Link>
        </Button>
      </div>
    );
  }

  const onSubmit = handleSubmit((values) => {
    reset.mutate({ token, new_password: values.newPassword });
  });

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-5" aria-label="Restablecer contraseña">
      {reset.isError && <Alert variant="destructive">{problemMessage(reset.error)}</Alert>}

      <div className="space-y-2">
        <Label htmlFor="newPassword">Nueva contraseña</Label>
        <Input
          id="newPassword"
          type="password"
          autoComplete="new-password"
          aria-invalid={errors.newPassword ? true : undefined}
          aria-describedby="newPassword-help"
          {...register("newPassword")}
        />
        <p
          id="newPassword-help"
          className={
            errors.newPassword ? "text-destructive text-sm" : "text-muted-foreground text-sm"
          }
        >
          {errors.newPassword?.message ??
            "Mínimo 12 caracteres. Una frase larga es una buena opción."}
        </p>
      </div>

      <div className="space-y-2">
        <Label htmlFor="confirmPassword">Repita la contraseña</Label>
        <Input
          id="confirmPassword"
          type="password"
          autoComplete="new-password"
          aria-invalid={errors.confirmPassword ? true : undefined}
          aria-describedby={errors.confirmPassword ? "confirmPassword-error" : undefined}
          {...register("confirmPassword")}
        />
        {errors.confirmPassword && (
          <p id="confirmPassword-error" className="text-destructive text-sm">
            {errors.confirmPassword.message}
          </p>
        )}
      </div>

      <Button type="submit" className="w-full" disabled={reset.isPending}>
        {reset.isPending ? "Guardando…" : "Guardar contraseña"}
      </Button>
    </form>
  );
}
