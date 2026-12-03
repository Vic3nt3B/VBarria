
import oracledb

from models.config import ErrorApp, leer_config_oracle, obtener_logger
from models.indicador import Indicador

_log = obtener_logger()

_SQL_INSERT_IND = """
    INSERT INTO historial_indicadores
        (codigo_indicador, nombre_indicador, unidad_medida, valor, fecha_indicador, usuario_consulta)
    VALUES (:codigo, :nombre, :unidad, :valor, :fecha, :usuario)"""

_SQL_SELECT_IND = """
    SELECT id_consulta, codigo_indicador, nombre_indicador, unidad_medida,
           valor, fecha_indicador, fecha_registro, usuario_consulta
      FROM historial_indicadores"""


class Repositorio:
    def __init__(self):
        self.conexion = None      
        self.cursor = None

    # ----------------------------- conexión ---------------------------------
    def conectar(self):
        cfg = leer_config_oracle()
        self.conexion = oracledb.connect(user=cfg["user"], password=cfg["password"], dsn=cfg["dsn"])
        self.cursor = self.conexion.cursor()

    def cerrar(self):
        for recurso in (self.cursor, self.conexion):
            try:
                if recurso is not None:
                    recurso.close()
            except oracledb.Error:
                pass
        self.cursor = self.conexion = None

    def _rollback(self):
        try:
            if self.conexion is not None:
                self.conexion.rollback()
        except oracledb.Error:
            pass

    def _escribir(self, sql, binds, mensaje_error):
        try:
            self.conectar()
            if isinstance(binds, list):
                self.cursor.executemany(sql, binds)
            else:
                self.cursor.execute(sql, binds)
            self.conexion.commit()
        except oracledb.IntegrityError:
            self._rollback()
            raise                             
        except oracledb.DatabaseError as e:
            self._rollback()
            _log.error("%s: %s", mensaje_error, e)
            raise ErrorApp(mensaje_error + " Intente más tarde.") from None
        finally:
            self.cerrar()

    def _leer(self, sql, binds, mensaje_error, limite=50):
        try:
            self.conectar()
            self.cursor.execute(sql, binds)
            return self.cursor.fetchmany(limite)
        except oracledb.DatabaseError as e:
            _log.error("%s: %s", mensaje_error, e)
            raise ErrorApp(mensaje_error + " Intente más tarde.") from None
        finally:
            self.cerrar()

    # ----------------------------- indicadores -------------------------------
    def guardar_indicadores(self, indicadores, usuario: str) -> int:
        filas = [{"codigo": i.codigo, "nombre": i.nombre, "unidad": i.unidad_medida,
                  "valor": i.valor, "fecha": i.fecha, "usuario": usuario} for i in indicadores]
        self._escribir(_SQL_INSERT_IND, filas, "No se pudo guardar en la base de datos.")
        return len(filas)

    def listar(self, codigo: str = None, limite: int = 50):
        if codigo:
            sql += " WHERE codigo_indicador = :codigo"
            binds = {"codigo": codigo}
        filas = self._leer(sql + " ORDER BY id_consulta DESC", binds,
                           "No se pudo leer el historial de la base de datos.", limite)
        return [Indicador(f[1], f[2], f[3], float(f[4]), f[5],
                          id_consulta=f[0], fecha_registro=f[6], usuario_consulta=f[7]) for f in filas]

    # ----------------------------- usuarios ----------------------------------
    def crear_usuario(self, username: str, password_hash: str) -> None:
        try:
            self._escribir("INSERT INTO usuarios (username, password_hash) VALUES (:username, :hash)",
                           {"username": username, "hash": password_hash},
                           "No se pudo registrar el usuario.")
        except oracledb.IntegrityError:
            raise ErrorApp("Ese nombre de usuario ya está registrado.") from None

    def buscar_hash(self, username: str):
        filas = self._leer("SELECT password_hash FROM usuarios WHERE username = :username",
                           {"username": username}, "No se pudo verificar el usuario.", 1)
        return filas[0][0] if filas else None
