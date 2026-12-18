# 11. Sistema de diseño (Fase 3, historia U-01)

Fuente de verdad de los tokens: `frontend/src/app/globals.css` (`:root`). Los componentes los consumen mediante clases de Tailwind
(`bg-primary`, `text-muted-foreground`, …); no se escriben colores sueltos en los componentes.

## Identidad

| Elemento | Decisión |
|----------|----------|
| Color principal | Azul oscuro `#0b2a52` (barra lateral, botones primarios, títulos) |
| Superficies | Blanco (`--card`) y gris muy claro (`--background` `#f5f6f8`) |
| Acento | Dorado discreto `#b8923b`: **solo decoración** (filete sobre los títulos, marca activa del menú). No alcanza 4.5:1 como texto sobre blanco, por eso nunca se usa como color de texto (hay una prueba que lo documenta) |
| Estados | `success` verde `#126a40` (oscurecido en la Fase 5: `#17794a` daba 4,4:1 sobre el fondo del distintivo), `warning` ámbar `#92400e`, `destructive` rojo `#b42318` |
| Tipografía | Inter (sans), cuerpo 14–16 px, títulos de página 24 px en negrita |
| Iconografía | `lucide-react`, siempre `aria-hidden` y acompañada de texto |
| Idioma / formato | Español de Colombia (`es-CO`); zona horaria de la iglesia (`America/Bogota`); pesos colombianos |

## Contraste (WCAG 2.1 AA) — verificado, no asumido

`src/lib/design-tokens.test.ts` lee los tokens **publicados** y calcula el contraste: texto de cada par `foreground/fondo` ≥ 4.5:1,
etiquetas de estado sobre su fondo translúcido (10 %) ≥ 4.5:1, anillo de foco y borde de campos ≥ 3:1 (WCAG 1.4.11).
La prueba detectó dos defectos reales que se corrigieron: el ámbar de «advertencia» (4.39:1 → `#92400e`) y el borde de los campos
(≈1.3:1 → `#7b8599`, ≥ 3:1). Además, **axe-core** (WCAG 2.0/2.1 A y AA) corre en Playwright sobre `/login`, `/`, `/calendario`,
`/cuenta` y el menú móvil abierto: 0 violaciones.

## Componentes

| Componente | Ubicación | Notas |
|------------|-----------|-------|
| `Button`, `Input`, `Label`, `Card`, `Badge`, `Alert` | `components/ui/` | Base tipo shadcn escrita a mano (el CLI de shadcn no es accesible desde esta sesión) |
| `Dialog` (modal y cajón lateral), `Toaster` | `components/ui/` | `@radix-ui/react-dialog` (foco atrapado, Esc, `Title` obligatorio) y `sonner` (región `aria-live`) |
| `PageHeader` | `components/shared/` | El único `h1` de la pantalla |
| `EmptyState` | `components/shared/` | Explica qué falta; nunca datos de relleno |
| `StatusBadge` | `components/shared/` | Tono + **icono** + texto: el estado no depende solo del color |
| `MoneyText` | `components/shared/` | Recibe la cadena decimal de la API; no calcula; valor inválido → «—» |
| `DateText` | `components/shared/` | Fecha sin hora no se desplaza por zona horaria; instantes se muestran en la zona de la iglesia |
| `DataTable` | `components/shared/` | Tabla semántica con `caption`, contenedor desplazable y enfocable, estado vacío |
| `ConfirmDialog` | `components/shared/` | Foco inicial en «Cancelar»; botón destructivo en rojo |
| `FormField` | `components/shared/` | Enlaza etiqueta, ayuda y error (`aria-describedby`, `aria-invalid`); el error se anuncia |
| `AppShell`, `SidebarNav`, `Header`, `MobileNav` | `components/layout/` | Ver abajo |

Uso por módulos (criterio «≥ 2 usos»): `DataTable`, `DateText`, `StatusBadge`, `ConfirmDialog` y `FormField` ya se usan en Mi cuenta y
en el panel; `MoneyText` se estrena con Finanzas (Fase 5) y tiene sus pruebas desde ahora.

## Navegación

- **10 ítems** (Inicio, Calendario, Familia pastoral, Tareas, Proyectos, Finanzas, Secretaría, Reuniones y actas, Documentos,
  Configuración). Cada rol ve solo lo que sus permisos permiten (`GET /auth/me` → `permissions`); es una **comodidad**, el backend
  decide siempre. Los módulos aún sin construir llevan la etiqueta «Pronto» y una página informativa sin datos de ejemplo.
- Escritorio (≥ 1024 px): barra lateral fija azul. Móvil/tableta: cajón modal (hamburguesa).
- Encabezado: iglesia, campana de notificaciones (sin contador hasta que exista la bandeja), persona y rol (enlace a *Mi cuenta*), cerrar sesión.
- Accesibilidad: enlace «Saltar al contenido», `nav` etiquetada, `aria-current="page"`, foco visible, cajón con foco atrapado y retorno del foco.

## Errores

404 (`not-found.tsx`), error inesperado (`error.tsx`, sin detalle técnico), último recurso (`global-error.tsx`), acceso denegado en la
interfaz (`ForbiddenView`) y avisos (`toast`) con mensajes en español traducidos del código de problema de la API (`problemMessage`).
