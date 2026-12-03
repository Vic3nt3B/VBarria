
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

# ----------------------------- API externa ---------------------------------
URL_BASE_API = "https://findic.cl/api/"  
TIMEOUT_SEGUNDOS = 10                     
MAX_REINTENTOS = 2                        
ESPERA_REINTENTO_SEG = 1

INDICADORES_PERMITIDOS = ("dolar", "euro", "uf", "utm", "ipc")
INDICADORES_CONVERTIBLES = ("dolar", "euro", "uf", "utm")  


MAX_INTENTOS_LOGIN = 3
BLOQUEO_LOGIN_SEG = 30


class ErrorApp(Exception):
    """Error propio del sistema. Su mensaje es seguro para mostrar al usuario
    (sin trazas, rutas ni credenciales); el detalle técnico va solo al log."""


def obtener_logger() -> logging.Logger:
    logger = logging.getLogger("ecotech")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    logger.propagate = False          
    try:
        ruta = Path(__file__).resolve().parent.parent / "logs"
        ruta.mkdir(exist_ok=True)
        h = RotatingFileHandler(ruta / "ecotech.log", maxBytes=500_000, backupCount=3, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
        logger.addHandler(h)
    except OSError:
        logger.addHandler(logging.NullHandler())   
    return logger


def leer_config_oracle() -> dict:
    cfg = {
        "user": os.environ.get("ORACLE_USER"),
        "password": os.environ.get("ORACLE_PASSWORD"),
        "dsn": os.environ.get("ORACLE_DSN"),
    }
    faltan = [f"ORACLE_{k.upper()}" for k, v in cfg.items() if not v]
    if faltan:
        raise ErrorApp("Falta configurar variables de entorno: " + ", ".join(faltan)
                       + ". Revisa el README (sección Puesta en marcha).")
    return cfg
