# ADR-0011 — Dinero, saldos derivados y pagos inmutables

**Estado:** Aceptado e implementado en la Fase 5 *(prompt: `NUMERIC(14,2)`, COP, saldos en backend)*. D-09 aplicada: el exceso se rechaza (422 `payment_exceeds_balance`); además se rechazan pagos con fecha futura y sobre facturas sin valor. La API solo acepta importes como cadena.

## Decisión
- Importes `NUMERIC(14,2)` con `CHECK > 0`; `currency CHAR(3)` por registro (COP inicial). En Python, `Decimal`; en JSON,
  **cadena** decimal (`"1250000.00"`); el frontend solo formatea (es-CO) y no calcula.
- **Sin saldo almacenado.** `saldo = total − Σ pagos no anulados`. El estado de pago (`pending/partial/paid/overdue`) es
  derivado; solo se persiste el ciclo de vida (`active/cancelled`).
- **Un único servicio de saldos** para obligaciones y facturas (`payments` apunta a una u otra), evitando lógica duplicada.
- **Pagos inmutables:** sin edición ni borrado; se **anulan** con motivo (`voided_*`), conservando la historia.
- **Concurrencia:** registrar un pago bloquea la fila padre (`SELECT … FOR UPDATE`) y valida el saldo dentro de la
  transacción. Un pago que exceda el saldo se rechaza (decisión D-09).
- `ON DELETE RESTRICT` en todo lo financiero. Auditoría de creación, anulación, cambios de importe/fecha y cancelación.
- Las pantallas muestran que los totales son **informativos**, no contabilidad. No se infieren saldos: lo que no se
  registra no se calcula.

## Alternativas
- *Saldo desnormalizado con triggers*: riesgo de inconsistencias; el volumen no lo justifica.
- *Enteros en centavos*: válido, pero el prompt fija `NUMERIC(14,2)`.
- *Tabla de pagos separada para facturas*: duplicaría lógica.

## Consecuencias
El listado calcula agregados con `LEFT JOIN … GROUP BY` o subconsultas; con índices `(organization_id, obligation_id)`
es suficiente. Un cambio a contabilidad formal sería un módulo nuevo, no una extensión de este.
