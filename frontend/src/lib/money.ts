/**
 * Captura de importes (ADR-0011). El frontend NO calcula dinero: solo valida y normaliza lo que la persona escribe
 * a la cadena decimal exacta que espera la API («1250000.50»). Sin separadores de miles: el punto y la coma son
 * ambiguos entre regiones, así que solo se admite uno como separador de centavos.
 */
const INPUT = /^\d{1,12}([.,]\d{1,2})?$/;

/** Devuelve la cadena decimal normalizada, o `null` si el texto no es un importe válido mayor que cero. */
export function parseMoneyInput(text: string): string | null {
  const value = text.trim().replace(",", ".");
  if (!INPUT.test(text.trim())) return null;
  if (!/[1-9]/.test(value)) return null; // cero no es un importe válido
  return value;
}

export const MONEY_HELP = "Solo números, sin puntos de miles. Use coma o punto para los centavos.";
export const MONEY_ERROR = "Escriba un importe mayor que cero, por ejemplo 1250000 o 1250000,50.";
