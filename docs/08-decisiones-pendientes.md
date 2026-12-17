# 8. Decisiones pendientes para usted

Cada punto trae alternativas y mi **recomendación**. Las marcadas ⚠ cambian arquitectura, seguridad, costo o alcance
y necesito su respuesta antes de la fase indicada. El resto procederé con la recomendación salvo que indique lo contrario.

| ID | Decisión | Alternativas | Recomendación | Necesaria antes de |
|----|----------|--------------|---------------|:------------------:|
| D-01 | **Proveedor y dominio de correo** (recuperación de contraseña y avisos) | a) API HTTP de un proveedor transaccional · b) SMTP de un proveedor existente · c) AWS SES | **Respondida (2026-12-17):** gratuito y **sin dominio propio por ahora**. Se construye un **adaptador** de correo (`console`/`smtp` para desarrollo, `brevo` por API HTTPS para el piloto); la recuperación de contraseña **no depende** del correo (hay restablecimiento asistido por `church_admin`/CLI). Detalle y límites en la sección «D-01 — análisis» abajo | ✔ Fase 2 (proveedor real: antes de Fase 6) |
| D-02 | **Datos de la iglesia piloto**: nombre visible y corto, ciudad, zona horaria, correo de Secretaría, quién recupera la cuenta | — | **Respondida parcialmente:** nombre «IPUC Barrios Unidos», ciudad Santa Rosa de Cabal (Risaralda), zona `America/Bogota`. **Falta el correo de Secretaría** (y quién recupera la cuenta) para el comando de alta | Fase 2 (falta correo) |
| D-03 | **Matriz de permisos** (doc 01 §1.3), en especial: ¿Secretaría ve y edita *Familia pastoral*? ¿Tesorería ve finanzas en el MVP? | a) Secretaría con acceso por defecto, revocable · b) Solo `church_admin`/`pastor` | **Respondida:** sí, Secretaría ve y edita *Familia pastoral* (opción a): permiso propio `pastoral:read/write`, revocable por `church_admin`, lectura auditada. *Tesorería/finanzas queda según doc 01 §1.3* (no se preguntó aparte) | ✔ Fase 2 |
| D-04 | **Fechas del 29 de febrero** (cumpleaños/aniversarios anuales) | a) 28-feb en años no bisiestos · b) 1-mar | (a) | Fase 4 |
| D-05 | **Destinatarios de recordatorios** y **anticipación de alertas de vencimiento** (facturas/compromisos) | Destinatarios: responsable + Secretaría / solo responsable / lista configurable. Vencimientos: `{7,1,0}` días | Responsable ∪ usuarios con rol `secretary`; vencimientos `{7,1,0}` configurable en Configuración | Fase 4 |
| D-06 | **Turnos de aseo/apertura/cierre recurrentes** (DOCX US-03) | a) Tareas puntuales creadas a mano (MVP) · b) Plantilla de turno recurrente que genera tareas | (a) en el MVP; (b) queda como P2 si resulta pesado crear turnos uno a uno. El prompt no pide recurrencia de tareas | Fase 4 |
| D-07 | **Editar una sola ocurrencia** de un evento recurrente | a) Solo cancelar una ocurrencia o cambiar toda la serie (MVP) · b) «Solo esta» y «esta y siguientes» | (a). Es el 90 % del uso y evita complejidad; (b) se añade después con `event_exceptions.kind='moved'` | Fase 4 |
| ⚠ D-08 | **«Actividades» de un proyecto** (aparecen en el DOCX, no en el prompt) | a) No incluirlas · b) `tasks.project_id` opcional (las actividades son tareas) | (b) — cambio mínimo, reutiliza Kanban; confirmar porque amplía alcance | Fase 5 |
| D-09 | **Pago que excede el saldo** | a) Rechazar · b) Permitir como «saldo a favor» | (a) en el MVP: evita errores de digitación y no es contabilidad | Fase 5 |
| ⚠ D-10 | **Entornos en Railway**: ¿solo `production` o también `staging`? | a) production + staging · b) solo production | (a) por seguridad de migraciones; implica duplicar servicios (costo — verificar precios vigentes en Railway) | Fase 7 |
| D-11 | **Categorías semilla** de eventos y facturas (las de tareas ya están en el prompt) | Eventos: «Culto», «Reunión», «Actividad especial», «Otro». Facturas: «Arriendo», «Agua», «Energía», «Gas», «Internet», «Otro» | Aceptar y editar en Configuración | Fase 4 |
| ⚠ D-12 | **Ajuste de secuencia**: worker + bandeja in-app en Fase 4 (en lugar de Fase 6) | a) Ajuste recomendado · b) Orden literal del prompt | (a) — ver doc 07 §7.1 | Fase 4 |
| D-13 | ~~TypeScript 6.0.x~~ → **TypeScript 5.9.3** en lugar de la última (7.0.2) | Resuelta en Fase 1: 7.x y 6.x chocan con `typescript-eslint`/`eslint-config-next`/`openapi-typescript` | 5.9.3 (ver spike F-07); se revisa al terminar el MVP | ✔ Fase 1 |
| D-14 | **SQLAlchemy síncrono** con psycopg 3 (FastAPI ejecuta rutas en *threadpool*) | a) Síncrono · b) Asíncrono (asyncpg) | (a): menos errores sutiles (carga perezosa, contexto RLS por transacción), suficiente para la carga esperada; migrable | Fase 1 |
| D-15 | **Nombre del repositorio**: el actual es `ecclesia_manager`; el prompt sugiere `ipuc-barrios-unidos/` | a) Usar este repo como raíz del monorepo · b) Renombrar | (a); el nombre del producto en la UI es «IPUC Barrios Unidos» | Fase 1 |
| D-16 | **Documentos**: tipos permitidos, tamaño máximo y retención | Propuesta: PDF, JPG, PNG, DOCX, XLSX; 10 MB; retención definida por la iglesia (se documenta; no se purga automáticamente en MVP) | Aceptar | Fase 5 |
| D-17 | **Datos reales**: ¿quién aporta y verifica proyectos, saldos, fechas y compromisos iniciales? | — | La iglesia (responsable autorizado). El sistema no precarga cifras; los ejemplos del prompt (sillas, techo, Corpentunida, etc.) son **solo** datos que usted registrará | Fase 5 |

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

## Aclaraciones sobre cosas que **no** voy a asumir

- No hay cifras, saldos, intereses ni condiciones de proyectos precargados (Corpentunida, «intereses 10M», etc.).
- No hay indicadores de diezmos, asistencia ni espiritualidad.
- No hay registro público de iglesias nuevas; las altas las hace el administrador de plataforma por comando.
- No se despliega nada en Railway ni se modifica ninguna base remota sin su autorización explícita.
