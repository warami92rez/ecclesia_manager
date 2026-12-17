"""Categorías semilla por iglesia (ADR-0013). Las de tareas vienen del prompt; las de eventos y facturas son
la propuesta mínima de D-11 (editables luego por la iglesia)."""

SEED_CATEGORIES: dict[str, tuple[str, ...]] = {
    "task": (
        "Aseo",
        "Apertura",
        "Preparación del templo",
        "Cierre",
        "Mantenimiento",
        "Administración",
        "Actividades especiales",
    ),
    "event": ("Culto", "Reunión", "Actividad especial", "Otro"),
    "bill": ("Arriendo", "Agua", "Energía", "Gas", "Internet", "Otro"),
}
