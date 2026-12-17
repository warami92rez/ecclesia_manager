import { z } from "zod";

export const MIN_PASSWORD_LENGTH = 12;
export const MAX_PASSWORD_LENGTH = 128;

export const loginSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, "Escriba su correo electrónico")
    .pipe(z.email("Escriba un correo válido")),
  password: z.string().min(1, "Escriba su contraseña").max(MAX_PASSWORD_LENGTH),
});
export type LoginValues = z.infer<typeof loginSchema>;

export const resetPasswordSchema = z
  .object({
    newPassword: z
      .string()
      .min(MIN_PASSWORD_LENGTH, `Debe tener al menos ${MIN_PASSWORD_LENGTH} caracteres`)
      .max(MAX_PASSWORD_LENGTH, `No puede superar ${MAX_PASSWORD_LENGTH} caracteres`),
    confirmPassword: z.string().min(1, "Repita la contraseña"),
  })
  .refine((v) => v.newPassword === v.confirmPassword, {
    message: "Las contraseñas no coinciden",
    path: ["confirmPassword"],
  });
export type ResetPasswordValues = z.infer<typeof resetPasswordSchema>;

export const changePasswordSchema = z
  .object({
    currentPassword: z.string().min(1, "Escriba su contraseña actual").max(MAX_PASSWORD_LENGTH),
    newPassword: z
      .string()
      .min(MIN_PASSWORD_LENGTH, `Debe tener al menos ${MIN_PASSWORD_LENGTH} caracteres`)
      .max(MAX_PASSWORD_LENGTH, `No puede superar ${MAX_PASSWORD_LENGTH} caracteres`),
    confirmPassword: z.string().min(1, "Repita la nueva contraseña"),
  })
  .refine((v) => v.newPassword === v.confirmPassword, {
    message: "Las contraseñas no coinciden",
    path: ["confirmPassword"],
  })
  .refine((v) => v.newPassword !== v.currentPassword, {
    message: "La nueva contraseña debe ser distinta de la actual",
    path: ["newPassword"],
  });
export type ChangePasswordValues = z.infer<typeof changePasswordSchema>;
