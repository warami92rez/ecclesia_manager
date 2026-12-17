# ADR-0019 — Panel con estados honestos y marco de aplicación

**Estado:** Implementado en la Fase 3

## Contexto
El panel de inicio se construye antes que los módulos que lo alimentan (calendario, tareas, finanzas…). El prompt prohíbe presentar
datos falsos como reales. Además, la interfaz debe adaptarse a los permisos sin que eso sea control de acceso.

## Decisión
1. **`GET /dashboard/summary`** devuelve una lista de *widgets* filtrada **en el backend** por los permisos del rol
   (`DASHBOARD_READ` para entrar; cada widget declara los permisos que lo habilitan). El frontend no decide qué se ve.
2. Cada widget tiene un `state`: `unavailable` (el módulo aún no existe), `empty` (existe y no hay registros) o `ready` (con filas).
   **Nunca se devuelven ceros ni muestras para un módulo inexistente.** Cuando llegue un módulo, se sustituye únicamente su
   *provider* en `services/dashboard.py`; el contrato y la interfaz no cambian.
3. El contrato declara todos los campos como obligatorios en la respuesta (`json_schema_serialization_defaults_required`) para que los tipos
   generados no tengan `undefined` espurios.
4. **Marco de aplicación** (`app/(app)/layout.tsx` → `AppShell`): comprueba la sesión, exige iglesia activa (o muestra el selector) y
   expone la sesión por contexto. La redirección a `/login` es comodidad; los permisos de interfaz (`PermissionGate`, menú) solo adaptan
   la vista: **el backend vuelve a comprobar cada petición**.
5. Al cambiar de iglesia se descarta toda la caché de React Query (los datos pertenecían a la iglesia anterior).
6. La lista «mis sesiones» está acotada a 50 (la sesión actual, la más reciente, siempre entra).

## Alternativas
- *Mostrar ceros hasta tener módulos*: induce a error (parece que «no hay nada» cuando «aún no existe»).
- *Filtrar widgets en el cliente*: duplica la matriz de permisos y expone la existencia de datos no autorizados.
- *Gráficas ahora (U-06)*: sin datos serían ejes vacíos; se difieren hasta tener datos reales (fases 4–5).

## Consecuencias
(+) Cada fase completa su widget sin romper el contrato. (−) Mientras tanto el panel es informativo, sin cifras; es lo correcto.
