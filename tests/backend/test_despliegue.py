"""
Preparación del despliegue (auditoría de despliegue, contingencia del Sprint 3).

Se comprueba lo que el servidor necesita para alojar la página sin sorpresas:
- GET /api/v1/health dice si la base de datos responde (healthcheck del contenedor).
- El LDAP institucional por ldaps:// valida el certificado cuando se indica la CA.
- La plantilla .env.production.example trae todas las variables obligatorias de la API.
- nginx acepta los PDF del registro (25 MB) y pasa /api/ a la API.
- La fecha de la descarga (HU11) es la de la ECMC.
- Ajustes de seguridad: límite de intentos de inicio de sesión, CSP y HSTS, MySQL 8.4 LTS y
  versiones exactas de Python en producción.
"""

import re
import ssl
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_core import PydanticUndefined

from app.core.config import Settings, settings
from app.db.session import get_db
from app.main import app
from app.services import export_service, ldap_service
from app.utils.file_validation import MAX_FILE_SIZE_MB

ROOT = Path(__file__).resolve().parents[2]


# --- Estado del servicio ---------------------------------------------------------------------

def test_health_responde_ok_con_la_base_de_datos():
    response = TestClient(app).get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_responde_503_sin_detalles_si_la_base_no_responde():
    class SinBase:
        def execute(self, *_args, **_kwargs):
            raise RuntimeError("Access denied for user 'simapci'@'10.0.0.5' (password: YES)")

    original = app.dependency_overrides[get_db]
    app.dependency_overrides[get_db] = lambda: SinBase()
    try:
        response = TestClient(app).get("/api/v1/health")
    finally:
        app.dependency_overrides[get_db] = original

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unavailable"}
    assert "simapci" not in response.text


# --- LDAP institucional ----------------------------------------------------------------------

def test_sin_ca_el_ldap_se_conecta_como_en_local(monkeypatch):
    monkeypatch.setattr(settings, "LDAP_TLS_CA_FILE", None)

    assert ldap_service._tls() is None


def test_con_la_ca_se_valida_el_certificado_del_ldap(monkeypatch, tmp_path):
    ca = tmp_path / "ldap-ca.pem"
    ca.write_text("-----BEGIN CERTIFICATE-----\n-----END CERTIFICATE-----\n")
    monkeypatch.setattr(settings, "LDAP_TLS_CA_FILE", str(ca))
    monkeypatch.setattr(settings, "LDAP_SERVER_URI", "ldaps://ldap.example.edu:636")

    tls = ldap_service._tls()
    server = ldap_service._server()

    assert tls.validate == ssl.CERT_REQUIRED
    assert tls.ca_certs_file == str(ca)
    assert server.ssl and server.tls.validate == ssl.CERT_REQUIRED


@pytest.mark.parametrize(
    ("grupo_del_usuario", "da_acceso"),
    [
        ("cn=admin_staff,ou=people,dc=planetexpress,dc=com", True),
        ("CN=Admin_Staff,OU=Groups,DC=yachaytech,DC=edu,DC=ec", True),
        ("cn=admin_staff_old,ou=people,dc=planetexpress,dc=com", False),
        ("cn=ex_admin_staff,ou=people,dc=planetexpress,dc=com", False),
        ("cn=otros,ou=admin_staff,dc=planetexpress,dc=com", False),
        ("no es un dn", False),
    ],
)
def test_memberof_exige_el_grupo_exacto(grupo_del_usuario, da_acceso):
    """Antes bastaba con que «admin_staff» apareciera dentro del DN del grupo."""
    assert ldap_service._is_group(grupo_del_usuario, "admin_staff") is da_acceso


def test_filtros_ldap_por_defecto_son_los_de_siempre():
    assert ldap_service._user_filter("professor") == "(uid=professor)"
    assert ldap_service._group_filter("admin_staff", "uid=professor,ou=people,dc=x") == (
        "(&(objectClass=group)(cn=admin_staff)(member=uid=professor,ou=people,dc=x))"
    )


def test_filtros_ldap_configurables_para_active_directory_y_escapados(monkeypatch):
    monkeypatch.setattr(settings, "LDAP_USER_FILTER", "(sAMAccountName={username})")
    monkeypatch.setattr(settings, "LDAP_GROUP_FILTER", "(&(objectClass=groupOfNames)(cn={group})(member={user_dn}))")

    assert ldap_service._user_filter("ana*)(cn=*") == r"(sAMAccountName=ana\2a\29\28cn=\2a)"
    assert ldap_service._group_filter("docentes", "uid=ana,dc=x") == (
        "(&(objectClass=groupOfNames)(cn=docentes)(member=uid=ana,dc=x))"
    )


def test_solo_se_piden_los_atributos_que_tiene_el_directorio():
    """Un OpenLDAP sin memberOf rechazaba la búsqueda del usuario y nadie podía entrar (503)."""
    from types import SimpleNamespace

    sin_memberof = SimpleNamespace(server=SimpleNamespace(schema=SimpleNamespace(
        attribute_types={"cn": 1, "mail": 1, "uid": 1})))
    sin_esquema = SimpleNamespace(server=SimpleNamespace(schema=None))

    assert ldap_service._user_attributes(sin_memberof) == ["cn", "mail", "uid"]
    assert ldap_service._user_attributes(sin_esquema) == ["cn", "mail", "uid", "memberOf"]
    assert ldap_service._user_attributes(object()) == ["cn", "mail", "uid", "memberOf"]


# --- Archivos del despliegue -----------------------------------------------------------------

def _variables(path: Path) -> set[str]:
    return {line.split("=", 1)[0] for line in path.read_text(encoding="utf-8").splitlines()
            if re.match(r"^[A-Z_]+=", line)}


def test_la_plantilla_de_produccion_trae_todas_las_variables_obligatorias():
    obligatorias = {name for name, field in Settings.model_fields.items() if field.default is PydanticUndefined}
    plantilla = _variables(ROOT / ".env.production.example")

    assert obligatorias <= plantilla, obligatorias - plantilla
    # Las que cambian entre desarrollo y producción también están
    assert {"DATABASE_URL", "COOKIE_SECURE", "BACKEND_CORS_ORIGINS", "LDAP_DEAN_GROUP_CN", "LDAP_TLS_CA_FILE"} <= plantilla


def test_la_plantilla_no_trae_secretos_de_desarrollo():
    texto = (ROOT / ".env.production.example").read_text(encoding="utf-8")

    assert "GoodNewsEveryone" not in texto  # clave del LDAP de prueba
    assert "your_secret_local_development_key" not in texto
    assert re.search(r"^SECRET_KEY=$", texto, re.MULTILINE)


def test_los_secretos_de_produccion_no_se_suben_a_github():
    ignorados = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()

    assert ".env.production" in ignorados
    assert "certs/" in ignorados


def test_nginx_acepta_los_pdf_del_registro_y_pasa_la_api():
    conf = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")

    limite = int(re.search(r"client_max_body_size (\d+)m;", conf).group(1))
    assert limite > MAX_FILE_SIZE_MB
    assert "location /api/" in conf and "proxy_pass http://api:8000;" in conf
    assert "try_files $uri /index.html;" in conf  # rutas del portal (SPA)


def _servicios(compose: str) -> dict[str, str]:
    """Bloque de texto de cada servicio de un docker-compose (sin depender de PyYAML)."""
    cuerpo = compose.split("\nservices:\n", 1)[1].split("\nvolumes:\n", 1)[0]
    partes = re.split(r"^  ([a-z]+):\n", cuerpo, flags=re.MULTILINE)[1:]
    return dict(zip(partes[::2], partes[1::2]))


def test_compose_de_produccion_solo_publica_la_pagina():
    servicios = _servicios((ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8"))

    assert set(servicios) == {"api", "web", "mysql"}
    assert "ports:" in servicios["web"]
    assert "ports:" not in servicios["api"] and "ports:" not in servicios["mysql"]
    assert 'profiles: ["db"]' in servicios["mysql"]
    assert "env_file: .env.production" in servicios["api"]


def test_el_script_de_arranque_aplica_migraciones_y_respeta_el_proxy():
    script = (ROOT / "docker" / "entrypoint.sh").read_bytes()

    assert b"\r\n" not in script  # con CRLF no se ejecuta en Linux (ver .gitattributes)
    assert b"alembic upgrade head" in script
    assert b"--proxy-headers" in script


# --- Ajustes de seguridad para producción ------------------------------------------------------

def _nginx() -> str:
    return (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")


def test_nginx_limita_los_intentos_de_inicio_de_sesion():
    conf = _nginx()

    zona = re.search(r"limit_req_zone \$binary_remote_addr zone=login:\d+m rate=(\d+)r/m;", conf)
    assert zona and int(zona.group(1)) <= 10
    assert "limit_req_status 429;" in conf
    bloque = conf.split("location = /api/v1/auth/login {", 1)[1].split("}", 1)[0]
    assert "limit_req zone=login" in bloque and "proxy_pass http://api:8000;" in bloque


def test_nginx_envia_csp_y_hsts_en_la_pagina():
    conf = _nginx()
    pagina = conf.split("location / {", 1)[1].split("}", 1)[0]

    for cabeceras in (conf.split("location", 1)[0], pagina):
        assert "Content-Security-Policy" in cabeceras
        assert "Strict-Transport-Security $hsts always;" in cabeceras
    csp = re.search(r'Content-Security-Policy "([^"]+)"', pagina).group(1)
    assert "script-src 'self';" in csp and "frame-ancestors 'none'" in csp and "object-src 'none'" in csp
    assert "unsafe-eval" not in csp
    # HSTS solo cuando la página llegó por HTTPS
    assert re.search(r'map \$forwarded_proto \$hsts \{\s*https\s+"max-age=\d+";\s*default\s+"";', conf)


def test_mysql_de_produccion_es_la_version_con_soporte():
    servicios = _servicios((ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8"))

    assert "image: mysql:8.4" in servicios["mysql"]


def _paquete(linea: str) -> str:
    return re.split(r"[<>=!~;\s#\[]", linea.strip(), maxsplit=1)[0].lower().replace("_", "-")


def test_produccion_instala_versiones_exactas():
    requisitos = [linea for linea in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
                  if linea.strip() and not linea.lstrip().startswith("#")]
    fijadas = {}
    for linea in (ROOT / "constraints.txt").read_text(encoding="utf-8").splitlines():
        if linea.strip() and not linea.startswith("#"):
            nombre, version = linea.split("==")
            fijadas[nombre.lower().replace("_", "-")] = version

    assert {_paquete(linea) for linea in requisitos} <= set(fijadas), set(map(_paquete, requisitos)) - set(fijadas)
    assert "pip install -r requirements.txt -c constraints.txt" in (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "-c constraints.txt" in (ROOT / "render.yaml").read_text(encoding="utf-8")


# --- Descarga (HU11) -------------------------------------------------------------------------

def test_la_fecha_de_la_descarga_es_la_de_la_ecmc():
    assert str(export_service.now().tzinfo) == "America/Guayaquil"


@pytest.mark.parametrize("fmt", ["csv", "xlsx", "pdf"])
def test_nombre_del_archivo_del_contrato(fmt):
    from datetime import datetime

    assert export_service.filename(fmt, datetime(2026, 12, 7)) == f"simapci-produccion-20261207.{fmt}"
