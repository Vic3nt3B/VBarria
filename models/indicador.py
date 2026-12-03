
import math
import re
import time
from decimal import ROUND_HALF_UP, Decimal

import requests

from models.config import (ESPERA_REINTENTO_SEG, MAX_REINTENTOS, TIMEOUT_SEGUNDOS,
                           URL_BASE_API, ErrorApp, obtener_logger)
from models.seguridad import validar_indicador

_log = obtener_logger()
_RE_FECHA_ISO = re.compile(r"\d{4}-\d{2}-\d{2}")


class Indicador:
    def __init__(self, codigo, nombre, unidad_medida, valor, fecha,
                 id_consulta=None, fecha_registro=None, usuario_consulta=None):
        self.id_consulta = id_consulta
        self.codigo = codigo
        self.nombre = nombre
        self.unidad_medida = unidad_medida
        self.valor = valor
        self.fecha = fecha
        self.fecha_registro = fecha_registro
        self.usuario_consulta = usuario_consulta

    def __str__(self):
        return (f"[{self.codigo.upper()}] {self.nombre} | "
                f"Valor: {self.valor:,.2f} {self.unidad_medida} | Fecha: {self.fecha}")

    # ----------------------------- consumo de la API -------------------------
    @classmethod
    def consultar_api(cls, codigo: str, usuario: str) -> "Indicador":
        if not usuario:
            raise ErrorApp("Debe iniciar sesión para usar esta función.")
        codigo = validar_indicador(codigo)      
        url = f"{URL_BASE_API}{codigo}"
        datos = cls._solicitar_json(url)
        try:
            return cls._desde_json(datos, codigo)
        except (ValueError, KeyError, TypeError) as e:
            _log.error("Formato inesperado en %s: %s: %s", url, type(e).__name__, e)
            raise ErrorApp("El servicio devolvió datos con un formato inesperado.") from None

    @staticmethod
    def _solicitar_json(url: str):
        motivo = ""
        for intento in range(1, MAX_REINTENTOS + 2):
            try:
                r = requests.get(url, timeout=TIMEOUT_SEGUNDOS,
                                 headers={"Accept": "application/json", "User-Agent": "EcoTech-Indicadores/1.0"})
                r.raise_for_status()        
                return r.json()               
            except requests.Timeout:
                motivo = "El servicio externo tardó demasiado en responder."
            except requests.ConnectionError:
                motivo = "No hay conexión con el servicio externo. Revise su internet."
            except requests.HTTPError as e:
                http = e.response.status_code if e.response is not None else 0
                _log.warning("HTTP %s en %s (intento %d)", http, url, intento)
                if http == 404:
                    raise ErrorApp("El indicador solicitado no existe en el servicio (HTTP 404).") from None
                if http != 429 and http < 500:
                    raise ErrorApp(f"El servicio rechazó la solicitud (HTTP {http}).") from None
                motivo = f"El servicio externo no está disponible por ahora (HTTP {http})."
            except ValueError:
                _log.error("Respuesta no JSON en %s", url)
                raise ErrorApp("El servicio devolvió una respuesta que no se pudo interpretar.") from None
            except requests.RequestException as e:
                _log.error("Error de requests en %s: %s", url, type(e).__name__)
                raise ErrorApp("No se pudo completar la consulta al servicio externo.") from None

            _log.warning("Falla transitoria en %s (intento %d): %s", url, intento, motivo)
            if intento <= MAX_REINTENTOS:
                time.sleep(ESPERA_REINTENTO_SEG)
        raise ErrorApp(motivo)

    @classmethod
    def _desde_json(cls, datos, codigo_solicitado: str) -> "Indicador":
        if not isinstance(datos, dict):
            raise TypeError("La respuesta no es un objeto JSON.")

        codigo = str(datos.get("codigo", codigo_solicitado)).strip().lower()
        if codigo != codigo_solicitado:
            raise ValueError("El código devuelto no coincide con el solicitado.")

        serie = datos.get("serie")
        if isinstance(serie, list):
            if not serie:
                raise ValueError("La serie viene vacía.")
            ultimo = max(serie, key=lambda fila: str(fila["fecha"]))
        else:
            ultimo = datos

        valor = ultimo["valor"]
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            raise ValueError("El valor no es numérico.")
        if not math.isfinite(valor) or abs(valor) >= 1e10:
            raise ValueError("El valor está fuera de rango.")

        fecha = str(ultimo["fecha"]).strip()
        if _RE_FECHA_ISO.match(fecha):
            fecha = fecha[:10]               
        if not fecha or len(fecha) > 30:
            raise ValueError("La fecha no es válida.")

        nombre = str(datos.get("nombre") or codigo.capitalize()).strip()[:100]
        unidad = str(datos.get("unidad_medida") or "N/D").strip()[:30]
        return cls(codigo, nombre, unidad, round(float(valor), 2), fecha)

    def convertir_desde_clp(self, monto: Decimal) -> Decimal:
        if self.valor <= 0:
            raise ErrorApp("El valor obtenido no permite realizar la conversión.")
        return (monto / Decimal(str(self.valor))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
