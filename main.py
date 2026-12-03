
import getpass
import time

from models.config import (BLOQUEO_LOGIN_SEG, INDICADORES_PERMITIDOS, MAX_INTENTOS_LOGIN,
                           ErrorApp, obtener_logger)
from models.indicador import Indicador
from models.repositorio import Repositorio
from models.seguridad import (hashear_password, validar_indicador, validar_monto, validar_opcion,
                              validar_password, validar_usuario, verificar_password)

_log = obtener_logger()
_LISTA_IND = "/".join(INDICADORES_PERMITIDOS)

# Estado de la sesión (en memoria): usuario autenticado y control de intentos fallidos.
sesion = {"usuario": None, "fallos": 0, "bloqueado_hasta": 0.0}


def pedir(texto: str) -> str:
    return input(texto).strip()


def imprimir_historial(registros):
    if not registros:
        print("No hay registros guardados todavía.")
        return
    print(f"\n{'ID':<5}{'IND':<6}{'VALOR':>14}  {'UNIDAD':<10}{'FECHA IND.':<12}{'REGISTRADO':<17}USUARIO")
    print("-" * 80)
    for r in registros:
        reg = r.fecha_registro.strftime("%Y-%m-%d %H:%M") if r.fecha_registro else "-"
        print(f"{r.id_consulta:<5}{r.codigo:<6}{r.valor:>14,.2f}  {r.unidad_medida:<10}"
              f"{r.fecha:<12}{reg:<17}{r.usuario_consulta}")


# ----------------------------- autenticación -------------------------------
def registrar(repo: Repositorio):
    usuario = validar_usuario(pedir("Nuevo usuario (3-30 caracteres): "))
    clave = validar_password(getpass.getpass("Contraseña (mín. 8, letras y números): "), nueva=True)
    if clave != getpass.getpass("Repita la contraseña: "):
        raise ErrorApp("Las contraseñas no coinciden.")
    repo.crear_usuario(usuario, hashear_password(clave))    
    _log.info("Usuario registrado: %s", usuario)
    print("\n✔ Usuario registrado. Ahora puede iniciar sesión.")


def iniciar_sesion(repo: Repositorio):
    restante = sesion["bloqueado_hasta"] - time.monotonic()
    if restante > 0:
        raise ErrorApp(f"Demasiados intentos fallidos. Espere {int(restante) + 1} segundos.")

    usuario = validar_usuario(pedir("Usuario: "))
    clave = validar_password(getpass.getpass("Contraseña: "))
    hash_guardado = repo.buscar_hash(usuario)
    if verificar_password(clave, hash_guardado) and hash_guardado is not None:
        sesion.update(usuario=usuario, fallos=0)
        _log.info("Inicio de sesión correcto: %s", usuario)
        print(f"\n✔ Bienvenido(a), {usuario}.")
        return

    sesion["fallos"] += 1
    _log.warning("Inicio de sesión fallido para: %s (fallo %d)", usuario, sesion["fallos"])
    if sesion["fallos"] >= MAX_INTENTOS_LOGIN:
        sesion.update(fallos=0, bloqueado_hasta=time.monotonic() + BLOQUEO_LOGIN_SEG)
        raise ErrorApp(f"Demasiados intentos fallidos. Acceso bloqueado por {BLOQUEO_LOGIN_SEG} segundos.")
    raise ErrorApp("Usuario o contraseña incorrectos.")       


# ----------------------------- menús ---------------------------------------
def menu_acceso(repo: Repositorio) -> bool:
    print("\n=========== ECOTECH SOLUTIONS - ACCESO ===========")
    print("1. Iniciar sesión\n2. Registrar nuevo usuario\n0. Salir")
    try:
        opcion = validar_opcion(pedir("Opción: "), ("0", "1", "2"))
        if opcion == "1":
            iniciar_sesion(repo)
        elif opcion == "2":
            registrar(repo)
        else:
            return False
    except ErrorApp as e:
        print(f"\n✖ {e}")
    return True


def menu_principal(repo: Repositorio) -> bool:
    usuario = sesion["usuario"]
    print(f"\n=========== MENÚ PRINCIPAL  (usuario: {usuario}) ===========")
    print("1. Consultar un indicador")
    print("2. Consultar y GUARDAR un indicador en la base de datos")
    print("3. Actualizar y guardar los 5 indicadores")
    print("4. Ver historial completo")
    print("5. Ver historial de un indicador")
    print("6. Convertir un monto en CLP a otra moneda/unidad")
    print("7. Cerrar sesión\n0. Salir")
    try:
        opcion = validar_opcion(pedir("Opción: "), tuple("01234567"))

        if opcion == "1":
            print("\n" + str(Indicador.consultar_api(pedir(f"Indicador ({_LISTA_IND}): "), usuario)))

        elif opcion == "2":
            ind = Indicador.consultar_api(pedir(f"Indicador ({_LISTA_IND}): "), usuario)
            repo.guardar_indicadores([ind], usuario)
            print(f"\n{ind}\n✔ Guardado en la base de datos.")

        elif opcion == "3":
            print("Consultando los indicadores, por favor espere...")
            obtenidos = []
            for codigo in INDICADORES_PERMITIDOS:     
                try:
                    ind = Indicador.consultar_api(codigo, usuario)
                    obtenidos.append(ind)
                    print("  ✔", ind)
                except ErrorApp as e:
                    print(f"  ✖ {codigo}: {e}")
            if obtenidos:
                repo.guardar_indicadores(obtenidos, usuario)
                print(f"\n✔ {len(obtenidos)} indicador(es) guardado(s) en la base de datos.")

        elif opcion == "4":
            imprimir_historial(repo.listar())

        elif opcion == "5":
            imprimir_historial(repo.listar(validar_indicador(pedir(f"Indicador ({_LISTA_IND}): "))))

        elif opcion == "6":
            monto = validar_monto(pedir("Monto en CLP (ej: 1500000): "))
            codigo = validar_indicador(pedir("Convertir a (dolar/euro/uf/utm): "), convertible=True)
            ind = Indicador.consultar_api(codigo, usuario)
            print(f"\n{monto:,.2f} CLP = {ind.convertir_desde_clp(monto):,.2f} {ind.codigo.upper()}")
            print(f"(Valor usado: {ind.valor:,.2f} {ind.unidad_medida} al {ind.fecha})")

        elif opcion == "7":
            sesion["usuario"] = None
            print("Sesión cerrada.")
            return True

        else:
            return False

    except ErrorApp as e:
        print(f"\n✖ {e}")                               
    except Exception as e:                            
        _log.exception("Error inesperado en el menú principal: %s", type(e).__name__)
        print("\n✖ Ocurrió un error inesperado. La operación fue cancelada.")
    input("\nPresione ENTER para continuar...")
    return True


def main():
    repo = Repositorio()
    print("Programa conectado a la API de indicadores - EcoTech Solutions")
    try:
        seguir = True
        while seguir:
            seguir = menu_principal(repo) if sesion["usuario"] else menu_acceso(repo)
    except (KeyboardInterrupt, EOFError):
        print("\nInterrupción detectada.")
    except Exception as e:
        _log.exception("Error inesperado fatal: %s", type(e).__name__)
        print("\n✖ Error inesperado. El programa se cerrará de forma controlada.")
    finally:
        sesion["usuario"] = None
    print("\nFIN DEL PROGRAMA")


if __name__ == "__main__":
    main()
