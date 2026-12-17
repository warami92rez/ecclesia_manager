"""Comandos administrativos de plataforma (alta de iglesias y usuarios, enlaces de restablecimiento).

Se ejecutan con el rol propietario de la BD (``DATABASE_URL_OWNER``), nunca desde la API:

    python -m app.cli.admin create-organization --name "IPUC Barrios Unidos" --short-name "Barrios Unidos" \\
        --city "Santa Rosa de Cabal, Risaralda" --admin-email <correo> --admin-name "<Nombre>"
    python -m app.cli.admin create-user --org barrios-unidos --email <correo> --name "<Nombre>" --role secretary
    python -m app.cli.admin reset-link --email <correo>

La contraseña se pide por teclado (o ``--password-stdin``): jamás como argumento, para que no quede en el
historial del intérprete ni en la lista de procesos.
"""

import argparse
import getpass
import sys
from collections.abc import Callable, Sequence

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.core.security import PasswordService
from app.services.platform import PlatformError, PlatformService

PasswordReader = Callable[[], str]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli.admin", description=__doc__.split("\n")[0]
    )
    parser.add_argument(
        "--password-stdin", action="store_true", help="leer la contraseña de la entrada estándar"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    org = sub.add_parser("create-organization", help="crea una iglesia y su primer church_admin")
    org.add_argument("--name", required=True)
    org.add_argument("--short-name", required=True)
    org.add_argument(
        "--slug", help="identificador en minúsculas (por defecto, derivado del nombre corto)"
    )
    org.add_argument("--city")
    org.add_argument("--timezone", default="America/Bogota")
    org.add_argument("--admin-email", required=True)
    org.add_argument("--admin-name", required=True)

    user = sub.add_parser("create-user", help="crea un usuario con membresía en una iglesia")
    user.add_argument("--org", required=True, help="slug de la iglesia")
    user.add_argument("--email", required=True)
    user.add_argument("--name", required=True)
    user.add_argument(
        "--role",
        required=True,
        choices=["church_admin", "secretary", "pastor", "treasurer", "deacon", "viewer"],
    )

    reset = sub.add_parser("reset-link", help="emite un enlace de restablecimiento de un solo uso")
    reset.add_argument("--email", required=True)
    return parser


def _read_password(use_stdin: bool) -> str:
    if use_stdin:
        return sys.stdin.readline().rstrip("\n")
    first = getpass.getpass("Contraseña (mínimo 12 caracteres): ")
    if getpass.getpass("Repita la contraseña: ") != first:
        raise PlatformError("Las contraseñas no coinciden.")
    return first


def run(
    argv: Sequence[str],
    *,
    settings: Settings | None = None,
    password_reader: PasswordReader | None = None,
    out: Callable[[str], None] = print,
) -> int:
    """Ejecuta un comando y devuelve el código de salida (0 = correcto)."""
    args = _build_parser().parse_args(argv)
    settings = settings or get_settings()
    if not settings.database_url_owner:
        out("Falta DATABASE_URL_OWNER: estos comandos requieren el rol propietario.")
        return 2
    reader = password_reader or (lambda: _read_password(args.password_stdin))
    engine = create_engine(settings.database_url_owner)
    try:
        with Session(engine) as session:
            service = PlatformService(session, settings, PasswordService(settings))
            try:
                if args.command == "create-organization":
                    password = reader()
                    created = service.create_organization(
                        name=args.name,
                        short_name=args.short_name,
                        slug=args.slug,
                        city=args.city,
                        timezone=args.timezone,
                        admin_email=args.admin_email,
                        admin_name=args.admin_name,
                        admin_password=password,
                    )
                    session.commit()
                    out(f"Iglesia creada: slug={created.slug} id={created.organization_id}")
                    out(f"church_admin creado: {args.admin_email} (id={created.admin_user_id})")
                elif args.command == "create-user":
                    user_id = service.create_user(
                        slug=args.org,
                        email=args.email,
                        full_name=args.name,
                        role=args.role,
                        password=reader(),
                    )
                    session.commit()
                    out(f"Usuario creado: {args.email} rol={args.role} id={user_id}")
                else:
                    link = service.issue_reset_link(email=args.email)
                    session.commit()
                    out("Enlace de un solo uso (entréguelo en persona; se muestra UNA vez):")
                    out(f"  /restablecer-contrasena?token={link.token}")
                    out(f"  Caduca: {link.expires_at.isoformat()}")
            except PlatformError as exc:
                session.rollback()
                out(f"Error: {exc}")
                return 1
    finally:
        engine.dispose()
    return 0


def main() -> None:
    configure_logging("WARNING", "console")
    raise SystemExit(run(sys.argv[1:]))


if __name__ == "__main__":
    main()
