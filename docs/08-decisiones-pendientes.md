# 8. Decisiones pendientes para usted

Cada punto trae alternativas y mi **recomendación**. Las marcadas ⚠ cambian arquitectura, seguridad, costo o alcance
y necesito su respuesta antes de la fase indicada. El resto procederé con la recomendación salvo que indique lo contrario.

| ID | Decisión | Alternativas | Recomendación | Necesaria antes de |
|----|----------|--------------|---------------|:------------------:|
| D-01 | **Proveedor y dominio de correo** (recuperación de contraseña y avisos) | a) API HTTP de un proveedor transaccional · b) SMTP · c) AWS SES · d) sin correo | **Resuelta (2026-12-17): (d) sin correo en producción por ahora** y sin dominio. Recuperación = restablecimiento asistido (enlace de un solo uso generado por `church_admin`/CLI, entregado en persona o por WhatsApp). Avisos = bandeja in-app. El adaptador de correo queda como extensión futura (ver «D-01 — análisis» y D-18) | ✔ Fase 2 |
| D-02 | **Datos de la iglesia piloto**: nombre visible y corto, ciudad, zona horaria, correo de Secretaría, quién recupera la cuenta | — | **Respondida parcialmente:** nombre «IPUC Barrios Unidos», ciudad Santa Rosa de Cabal (Risaralda), zona `America/Bogota`. **Falta el correo de Secretaría** (y quién recupera la cuenta) para el comando de alta | Fase 2 (**falta correo** de Secretaría y quién recupera la cuenta; solo se necesitan para el alta por CLI, no se envía correo) |
| D-03 | **Matriz de permisos** (doc 01 §1.3), en especial: ¿Secretaría ve y edita *Familia pastoral*? ¿Tesorería ve finanzas en el MVP? | a) Secretaría con acceso por defecto, revocable · b) Solo `church_admin`/`pastor` | **Respondida:** sí, Secretaría ve y edita *Familia pastoral* (opción a): permiso propio `pastoral:read/write`, revocable por `church_admin`, lectura auditada. *Tesorería/finanzas queda según doc 01 §1.3* (no se preguntó aparte) | ✔ Fase 2 |
| D-04 | **Fechas del 29 de febrero** (cumpleaños/aniversarios anuales) | a) 28-feb en años no bisiestos · b) 1-mar | (a) | ✔ Fase 4 (aplicada con la recomendación) |
| D-05 | **Destinatarios de recordatorios** y **anticipación de alertas de vencimiento** (facturas/compromisos) | Destinatarios: responsable + Secretaría / solo responsable / lista configurable. Vencimientos: `{7,1,0}` días | Responsable ∪ usuarios con rol `secretary`; vencimientos `{7,1,0}` configurable en Configuración | ✔ Fase 4 (aplicada con la recomendación) |
| D-06 | **Turnos de aseo/apertura/cierre recurrentes** (DOCX US-03) | a) Tareas puntuales creadas a mano (MVP) · b) Plantilla de turno recurrente que genera tareas | (a) en el MVP; (b) queda como P2 si resulta pesado crear turnos uno a uno. El prompt no pide recurrencia de tareas | ✔ Fase 4 (aplicada con la recomendación) |
| D-07 | **Editar una sola ocurrencia** de un evento recurrente | a) Solo cancelar una ocurrencia o cambiar toda la serie (MVP) · b) «Solo esta» y «esta y siguientes» | (a). Es el 90 % del uso y evita complejidad; (b) se añade después con `event_exceptions.kind='moved'` | ✔ Fase 4 (aplicada con la recomendación) |
| D-08 | **«Actividades» de un proyecto** (aparecen en el DOCX, no en el prompt) | a) No incluirlas · b) `tasks.project_id` opcional (las actividades son tareas) | **Resuelta: (b)** confirmada por usted | ✔ Fase 5 (aplicada) |
| D-09 | **Pago que excede el saldo** | a) Rechazar · b) Permitir como «saldo a favor» | (a) en el MVP: evita errores de digitación y no es contabilidad | ✔ Fase 5 (aplicada con la recomendación) |
| ⚠ D-10 | **Entornos en Railway**: ¿solo `production` o también `staging`? | a) production + staging · b) solo production | (a) por seguridad de migraciones; implica duplicar servicios (costo — verificar precios vigentes en Railway) | Fase 7 |
| D-11 | **Categorías semilla** de eventos y facturas (las de tareas ya están en el prompt) | Eventos: «Culto», «Reunión», «Actividad especial», «Otro». Facturas: «Arriendo», «Agua», «Energía», «Gas», «Internet», «Otro» | Aceptar y editar en Configuración | ✔ Fase 4 (aplicada con la recomendación) |
| D-12 | **Ajuste de secuencia**: worker + bandeja in-app en Fase 4 (en lugar de Fase 6) | a) Ajuste recomendado · b) Orden literal del prompt | (a) — ver doc 07 §7.1 | ✔ Fase 4 (aplicada; el worker aún no está desplegado en Railway: decisión de costo pendiente) |
| D-13 | ~~TypeScript 6.0.x~~ → **TypeScript 5.9.3** en lugar de la última (7.0.2) | Resuelta en Fase 1: 7.x y 6.x chocan con `typescript-eslint`/`eslint-config-next`/`openapi-typescript` | 5.9.3 (ver spike F-07); se revisa al terminar el MVP | ✔ Fase 1 |
| D-14 | **SQLAlchemy síncrono** con psycopg 3 (FastAPI ejecuta rutas en *threadpool*) | a) Síncrono · b) Asíncrono (asyncpg) | (a): menos errores sutiles (carga perezosa, contexto RLS por transacción), suficiente para la carga esperada; migrable | Fase 1 |
| D-15 | **Nombre del repositorio**: el actual es `ecclesia_manager`; el prompt sugiere `ipuc-barrios-unidos/` | a) Usar este repo como raíz del monorepo · b) Renombrar | (a); el nombre del producto en la UI es «IPUC Barrios Unidos» | Fase 1 |
| D-16 | **Documentos**: tipos permitidos, tamaño máximo y retención | Propuesta: PDF, JPG, PNG, DOCX, XLSX; 10 MB; retención definida por la iglesia (se documenta; no se purga automáticamente en MVP) | Aceptar. **Fase 5: la subida de archivos se difiere** hasta que usted decida almacenamiento y costo (D-19); los tipos/tamaños siguen siendo la propuesta | Fase 5→6 (pendiente de su decisión) |
| D-17 | **Datos reales**: ¿quién aporta y verifica proyectos, saldos, fechas y compromisos iniciales? | — | La iglesia (responsable autorizado). El sistema no precarga cifras; los ejemplos del prompt (sillas, techo, Corpentunida, etc.) son **solo** datos que usted registrará | ✔ Fase 5 (aplicada: sin datos precargados) |
| D-18 | **WhatsApp para notificaciones** (solo si es gratis) | a) API oficial (WhatsApp Business Platform) · b) librerías no oficiales · c) enlace manual `wa.me` · d) nada | **Resuelta: (d) por ahora.** La API oficial es de pago por mensaje (plantillas de utilidad cobrables) y (b) infringe los términos de WhatsApp (riesgo de bloqueo del número). Opcional futuro (c): botón «Compartir por WhatsApp» que abre un mensaje prellenado, gratis y manual. Ver «D-18 — análisis» | ✔ Fase 2 |
| D-19 | **Regla de costo: no integrar nada que genere un pago adicional** (correo con dominio, WhatsApp oficial, SMS, planes de pago de terceros, etc.) | — | **Resuelta (2026-12-17):** vigente hasta que la aplicación esté desplegada y se evalúe su comportamiento; entonces se reabren D-01/D-18. Cualquier propuesta con costo se presenta primero y no se implementa sin su visto bueno. Pendiente de aclarar en Fase 7: el costo del propio plan de Railway (verificar precios vigentes) | ✔ regla permanente |
| D-20 | **Alcance de la Fase 6** (el prompt dice «Actas y notificaciones») | a) Actas + Configuración + preferencias + limpieza + actividad reciente · b) Solo actas y avisos | **Aplicada (a)** por mí, confirmada por usted (Fase 6 aprobada, 2026-12-19) — ver doc 15 |
| D-21 | **Diferir outbox/correo (W-03/W-04) y documentos** en la Fase 6 | a) Diferir por D-19 · b) Construir la outbox sin canal | **Aplicada (a)**, confirmada por usted: sin canal de correo una outbox no entregaría nada; archivos esperan ADR-0012 |
| D-22 | **Inmutabilidad de actas y acuerdos** | a) No se borran; acta aprobada inmutable pero reabrible con auditoría · b) Editables siempre | **Aplicada (a)**, confirmada por usted |
| D-23 | **Zona horaria de la iglesia** editable en la interfaz | a) No (solo CLI) · b) Sí | **Aplicada (a)**, confirmada por usted: moverla altera horas ya guardadas |
| D-24 | **Invitar personas sin correo** | a) Cuenta + enlace de un solo uso entregado a mano · b) Esperar al correo | **Aplicada (a)**, confirmada por usted — ADR-0020 |

## D-01 — análisis (correo gratuito sin dominio)

Hallazgos verificados el 2026-12-17 (fuentes oficiales o de documentación; conviene confirmarlos en la cuenta real):

- **Railway:** el SMTP saliente solo está disponible en planes **Pro o superiores**; en Free/Trial/Hobby hay que usar un
  proveedor con **API HTTP** ([Railway — outbound networking](https://docs.railway.com/networking/outbound-networking)). Por eso se descarta
  SMTP directo (incluido Gmail por SMTP) salvo que se contrate Pro.
- **Resend (gratis, 100/día):** sin dominio verificado solo permite enviar al correo del dueño de la cuenta
  ([Resend — error 403](https://resend.com/docs/knowledge-base/403-error-resend-dev-domain)). **No sirve** para recuperar contraseñas de otras personas.
- **Brevo (gratis, 300/día, API y SMTP):** el plan gratuito basta en volumen, pero su ayuda indica que enviar **desde una
  dirección gratuita** (gmail/yahoo/outlook) provoca rechazo o filtrado, y que Brevo sustituye ese remitente
  ([Brevo — requisitos de Gmail/Yahoo/Microsoft](https://help.brevo.com/hc/en-us/articles/14925263522578)). Sin dominio la entregabilidad
  es **incierta**; no se ha comprobado que una cuenta gratuita permita verificar un remitente de Gmail.
- **Mailtrap (gratis):** su producto de pruebas (*sandbox*) no entrega a destinatarios reales; el envío real exige verificar un dominio.

**Conclusión honesta:** no existe una opción gratuita **y** fiable que envíe a cualquier destinatario sin un dominio propio. Con
ello:

1. **Fase 2** no necesita correo real: adaptador `EmailSender` con drivers `console` (log local) y `smtp` (Mailpit en desarrollo).
2. **Restablecimiento asistido**: `church_admin` (o la CLI de plataforma) genera un enlace de un solo uso (mismo token de
   256 bits, hash en BD, caducidad corta) que entrega en persona o por WhatsApp. Así la recuperación no depende del correo
   mientras no haya dominio.
3. **Piloto:** driver `brevo` por API HTTPS (el que mejor encaja con el plan gratuito de Railway); la prueba real (¿acepta
   el remitente sin dominio? ¿llega a la bandeja principal?) se hace con **su cuenta** antes de la Fase 6, y el resultado se
   registra aquí. Alternativa a evaluar si Brevo falla: API de Gmail (HTTPS) con la cuenta de la iglesia.
4. Si más adelante se adquiere un dominio (≈ costo anual bajo; verificar precio vigente), se configuran SPF/DKIM/DMARC y se
   cambia solo la variable de entorno del remitente; no hay cambio de código.

### Decisión final del usuario (2026-12-17)

«Por el momento para producción no vamos a usar correo.» Consecuencias: no se configura proveedor ni dominio; el canal
`email` del outbox queda **definido pero deshabilitado** (no se implementa el envío hasta que se decida lo contrario);
Mailpit solo en desarrollo; los avisos y recordatorios llegan **solo a la bandeja in-app** (la Secretaría debe abrir la
aplicación para verlos — riesgo R-08 reformulado).

## D-18 — análisis (WhatsApp gratuito)

Verificado el 2026-12-17 con documentación de Meta y guías de terceros (las tarifas exactas para Colombia **no** se pudieron confirmar):

- Desde el 1-jul-2025 la [plataforma oficial de WhatsApp Business](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing) cobra **por mensaje**
  entregado según categoría y país. Un recordatorio iniciado por la iglesia fuera de la ventana de 24 h solo puede ser una **plantilla**
  aprobada, y las de utilidad son cobrables ([resumen de Twilio](https://support.twilio.com/hc/en-us/articles/30304057900699-Notice-Changes-to-WhatsApp-s-Pricing-July-2025)); además exige cuenta de Meta Business y verificación.
  Las fuentes discrepan sobre si queda algún volumen gratuito: **no hay un canal gratuito fiable** para recordatorios.
- Las librerías no oficiales (emulan WhatsApp Web) son gratuitas pero **contravienen los términos de uso** y pueden bloquear el
  número de la iglesia; se descartan.
- Opción sin costo y permitida: **enlace `wa.me`** con texto prellenado (acción manual de la persona). No es integración ni
  notificación automática; puede añadirse más adelante como botón (p. ej. para compartir el enlace de restablecimiento) sin cambiar la arquitectura.

## Aclaraciones sobre cosas que **no** voy a asumir

- No hay cifras, saldos, intereses ni condiciones de proyectos precargados (Corpentunida, «intereses 10M», etc.).
- No hay indicadores de diezmos, asistencia ni espiritualidad.
- No hay registro público de iglesias nuevas; las altas las hace el administrador de plataforma por comando.
- No se despliega nada en Railway ni se modifica ninguna base remota sin su autorización explícita.
