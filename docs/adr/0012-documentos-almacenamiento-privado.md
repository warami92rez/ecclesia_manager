# ADR-0012 — Documentos: almacenamiento privado y vínculos tipados

**Estado:** Propuesto — **sin implementar**: la subida de archivos se difirió en la Fase 5 hasta que se decida el almacenamiento y su costo (D-19)

## Contexto
Soportes y comprobantes son sensibles y no deben guardarse como binarios en PostgreSQL. El DOCX propone `entity_type`/
`entity_id` polimórfico, que impide claves foráneas e invita a referencias huérfanas o cruzadas entre iglesias.

## Decisión
- **Binarios** en un bucket **privado** compatible con S3 (Railway Buckets documenta API S3 y privacidad por defecto);
  acceso mediante `boto3`/cliente S3 con credenciales por variables de entorno.
- **Metadatos** en `documents` y vínculos en `document_links` con **FKs tipadas y compuestas** (una columna por tipo
  de entidad) y `CHECK` «exactamente una». Acceso a un documento = permiso de lectura sobre alguna entidad vinculada.
- **Clave de objeto** `org/{organization_id}/{uuid}`, con `CHECK` en BD de que la clave incluye el tenant.
- **Subida:** límite de tamaño (propuesto 10 MB), lista blanca de extensiones/MIME, **detección de tipo por contenido**,
  `sha256`, nombre original solo como metadato. **Integridad:** el cliente declara `size_bytes` y `sha256` en campos previos al
  archivo y el backend los compara con lo recibido y rechaza si difieren, porque el proxy de Next.js trunca cuerpos que superan
  su límite sin avisar y reescribe `Content-Length` (verificado en el spike F-07). La interfaz valida el tamaño antes de enviar.
- **Descarga:** por el backend (autoriza → lee del bucket → transmite) con `Content-Disposition: attachment`,
  `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`. No se exponen URLs del bucket al navegador en el MVP.
- **Borrado lógico** (`deleted_at`) y purga diferida; sin listado de objetos desde el cliente.
- Sin antivirus en el MVP (riesgo R-11 aceptado y documentado).

## Alternativas
- *URLs prefirmadas*: ahorran ancho de banda pero hay que verificar el comportamiento de URLs prefirmadas en Railway
  Buckets y la gestión de caducidad; se evalúa post-MVP.
- *Guardar en PostgreSQL (`bytea`/Large Objects)*: infla backups y complica; descartado por el DOCX.
- *Referencia polimórfica*: sin integridad; descartada.

## Consecuencias
El backend transmite los archivos (carga adicional, aceptable por volumen). Añadir un tipo de entidad exige una migración
(columna + `CHECK`) — es deliberado.
