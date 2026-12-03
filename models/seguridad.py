
import re
from decimal import Decimal, InvalidOperation

import bcrypt

from models.config import ErrorApp, INDICADORES_CONVERTIBLES, INDICADORES_PERMITIDOS

_RE_USUARIO = re.compile(r"[A-Za-z0-9_.-]{3,30}")
_RE_MONTO = re.compile(r"\d{1,12}([.,]\d{1,2})?")
MAX_BYTES_BCRYPT = 72      


_HASH_SENUELO = bcrypt.hashpw(b"senuelo-no-usar", bcrypt.gensalt())


# ----------------------------- bcrypt --------------------------------------
def hashear_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verificar_password(password: str, hash_guardado) -> bool:
    try:
        if hash_guardado is None:
            bcrypt.checkpw(password.encode("utf-8"), _HASH_SENUELO)
            return False
        return bcrypt.checkpw(password.encode("utf-8"), hash_guardado.encode("utf-8"))
    except (ValueError, TypeError):
        return False       


# ----------------------------- validaciones --------------------------------
def validar_usuario(texto: str) -> str:
    texto = (texto or "").strip()
    if not texto:
        raise ErrorApp("El nombre de usuario no puede estar vacío.")
    if not _RE_USUARIO.fullmatch(texto):
        raise ErrorApp("Usuario inválido: use 3 a 30 caracteres (letras, números, '.', '-' o '_').")
    return texto


def validar_password(texto: str, nueva: bool = False) -> str:
    if not (texto or "").strip():
        raise ErrorApp("La contraseña no puede estar vacía.")
    if any(ord(c) < 32 or ord(c) == 127 for c in texto) or len(texto.encode("utf-8")) > MAX_BYTES_BCRYPT:
        raise ErrorApp("La contraseña ingresada no es válida.")
    if nueva:
        if len(texto) < 8:
            raise ErrorApp("La contraseña debe tener al menos 8 caracteres.")
        if not (re.search(r"[A-Za-z]", texto) and re.search(r"\d", texto)):
            raise ErrorApp("La contraseña debe incluir letras y números.")
    return texto


def validar_indicador(texto: str, convertible: bool = False) -> str:
    codigo = (texto or "").strip().lower()
    if not codigo:
        raise ErrorApp("Debe indicar un indicador.")
    if codigo not in INDICADORES_PERMITIDOS:
        raise ErrorApp("Indicador no permitido. Opciones válidas: " + ", ".join(INDICADORES_PERMITIDOS) + ".")
    if convertible and codigo not in INDICADORES_CONVERTIBLES:
        raise ErrorApp("Ese indicador no sirve para convertir montos. Use: "
                       + ", ".join(INDICADORES_CONVERTIBLES) + ".")
    return codigo


def validar_monto(texto: str) -> Decimal:
    texto = (texto or "").strip()
    if not texto:
        raise ErrorApp("El monto no puede estar vacío.")
    if not _RE_MONTO.fullmatch(texto):
        raise ErrorApp("Monto inválido: use solo números (ej: 150000 o 1250.50).")
    try:
        monto = Decimal(texto.replace(",", "."))
    except InvalidOperation:
        raise ErrorApp("Monto inválido.") from None
    if monto <= 0:
        raise ErrorApp("El monto debe ser mayor que cero.")
    return monto


def validar_opcion(texto: str, validas) -> str:
    opcion = (texto or "").strip()
    if opcion not in validas:
        raise ErrorApp("Opción no válida. Intente nuevamente.")
    return opcion
