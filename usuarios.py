import streamlit as st
import psycopg2
import hashlib
import secrets
import hmac

from database import conectar_db


# ==========================================
# ROLES Y PERMISOS
# ==========================================

ROLES = [
    "Administrador",
    "Vendedor",
    "Encargado de inventario"
]

PERMISOS = {
    "Administrador": [
        "Inicio",
        "Punto de Venta",
        "Inventario",
        "Productos",
        "Proveedores",
        "Reportes",
        "Usuarios"
    ],

    "Vendedor": [
        "Punto de Venta"
    ],

    "Encargado de inventario": [
        "Inicio",
        "Inventario",
        "Productos"
    ]
}


def tiene_permiso(rol, modulo):
    return modulo in PERMISOS.get(rol, [])


def exigir_permiso(modulo):

    rol = st.session_state.get("rol")

    if not tiene_permiso(rol, modulo):
        st.error(
            "No tienes autorización para acceder a este módulo."
        )
        st.stop()


def exigir_administrador():

    exigir_permiso("Usuarios")


# ==========================================
# CONFIGURACIÓN DE CONTRASEÑAS
# ==========================================

ITERACIONES = 600000
LONGITUD_MINIMA = 6
LONGITUD_MAXIMA = 20


def generar_password_hash(password):

    salt = secrets.token_hex(16)

    resultado = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        ITERACIONES
    )

    return (
        f"pbkdf2_sha256${ITERACIONES}$"
        f"{salt}${resultado.hex()}"
    )


def verificar_password(password, password_guardada):

    try:

        partes = password_guardada.split("$")

        if len(partes) == 4 and partes[0] == "pbkdf2_sha256":

            iteraciones = int(partes[1])

            if iteraciones <= 0 or iteraciones > 2000000:
                return False

            salt = partes[2]
            hash_guardado = partes[3]

            resultado = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                salt.encode("utf-8"),
                iteraciones
            )

            return hmac.compare_digest(
                resultado.hex(),
                hash_guardado
            )

        # Compatibilidad con SHA-256 anterior

        hash_antiguo = hashlib.sha256(
            password.encode("utf-8")
        ).hexdigest()

        return hmac.compare_digest(
            hash_antiguo,
            password_guardada
        )

    except (ValueError, TypeError, AttributeError):
        return False


def validar_password(password):

    if len(password) < LONGITUD_MINIMA:
        return False

    if len(password) > LONGITUD_MAXIMA:
        return False

    return True


# ==========================================
# COMPROBAR USUARIOS REGISTRADOS
# ==========================================

def contar_usuarios():

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            SELECT COUNT(*)
            FROM usuarios
        """)

        return cursor.fetchone()[0]

    finally:

        cursor.close()
        conexion.close()


# ==========================================
# CONFIGURAR PRIMER ADMINISTRADOR
# ==========================================

def configurar_administrador_inicial():

    st.title("Farmacia Liebe")
    st.subheader("Configuración inicial")

    st.info(
        "Todavía no hay usuarios registrados. "
        "Crea el primer administrador para comenzar."
    )

    with st.form("configurar_administrador"):

        nombre = st.text_input(
            "Nombre del administrador"
        )

        usuario = st.text_input(
            "Nombre de usuario"
        )

        password = st.text_input(
            "Crear contraseña",
            type="password",
            max_chars=LONGITUD_MAXIMA,
            help="Utiliza entre 6 y 20 caracteres."
        )

        confirmar = st.text_input(
            "Confirmar contraseña",
            type="password",
            max_chars=LONGITUD_MAXIMA
        )

        guardar = st.form_submit_button(
            "Crear administrador",
            use_container_width=True
        )

    if guardar:

        if not nombre.strip() or not usuario.strip() or not password:

            st.warning("Completa todos los campos.")

        elif not validar_password(password):

            st.warning(
                "La contraseña debe tener entre 6 y 20 caracteres."
            )

        elif password != confirmar:

            st.error("Las contraseñas no coinciden.")

        else:

            conexion = conectar_db()
            cursor = conexion.cursor()

            try:

                cursor.execute("""
                    LOCK TABLE usuarios IN SHARE ROW EXCLUSIVE MODE
                """)

                cursor.execute("""
                    SELECT COUNT(*)
                    FROM usuarios
                """)

                if cursor.fetchone()[0] > 0:

                    st.error(
                        "Ya existe un usuario. "
                        "Recarga la página e inicia sesión."
                    )
                    return

                password_hash = generar_password_hash(password)

                cursor.execute("""
                    INSERT INTO usuarios
                    (nombre, usuario, password, rol)
                    VALUES (%s, %s, %s, %s)
                """, (
                    nombre.strip(),
                    usuario.strip(),
                    password_hash,
                    "Administrador"
                ))

                conexion.commit()

                st.success(
                    "Administrador creado correctamente. "
                    "Ahora puedes iniciar sesión."
                )

                st.rerun()

            except psycopg2.Error as error:

                conexion.rollback()

                st.error(
                    f"No se pudo crear el administrador: {error}"
                )

            finally:

                cursor.close()
                conexion.close()


# ==========================================
# VERIFICAR INICIO DE SESIÓN
# ==========================================

def verificar_acceso(usuario, password):

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            SELECT id, nombre, usuario, password, rol
            FROM usuarios
            WHERE usuario = %s
        """, (usuario.strip(),))

        resultado = cursor.fetchone()

        if not resultado:
            return None

        id_usuario = resultado[0]
        nombre = resultado[1]
        usuario_db = resultado[2]
        password_guardada = resultado[3]
        rol = resultado[4]

        if rol not in ROLES:
            return None

        if not verificar_password(password, password_guardada):
            return None

        # Actualizar contraseñas antiguas al nuevo formato

        if not password_guardada.startswith("pbkdf2_sha256$"):

            nuevo_hash = generar_password_hash(password)

            cursor.execute("""
                UPDATE usuarios
                SET password = %s
                WHERE id = %s
            """, (nuevo_hash, id_usuario))

            conexion.commit()

        return nombre, usuario_db, rol

    finally:

        cursor.close()
        conexion.close()


# ==========================================
# PANTALLA DE INICIO DE SESIÓN
# ==========================================

def mostrar_login():

    if contar_usuarios() == 0:

        configurar_administrador_inicial()
        return

    st.title("Farmacia Liebe")
    st.subheader("Inicio de sesión")

    with st.form("formulario_login"):

        usuario = st.text_input("Usuario")

        password = st.text_input(
            "Contraseña",
            type="password"
        )

        ingresar = st.form_submit_button(
            "Ingresar",
            use_container_width=True
        )

    if ingresar:

        try:

            if not usuario.strip() or not password:
                st.warning("Ingresa tu usuario y contraseña.")
                return

            resultado = verificar_acceso(
                usuario,
                password
            )

            if resultado:

                st.session_state["autenticado"] = True
                st.session_state["nombre_usuario"] = resultado[0]
                st.session_state["usuario"] = resultado[1]
                st.session_state["rol"] = resultado[2]

                st.success("Inicio de sesión correcto.")
                st.rerun()

            else:

                st.error("Usuario o contraseña incorrectos.")

        except Exception:

            st.error(
                "No se pudo verificar el acceso. "
                "Comprueba la conexión con la base de datos."
            )


# ==========================================
# CERRAR SESIÓN
# ==========================================

def cerrar_sesion():

    for clave in [
        "autenticado",
        "nombre_usuario",
        "usuario",
        "rol"
    ]:

        st.session_state.pop(clave, None)

    st.rerun()


# ==========================================
# REGISTRAR NUEVOS USUARIOS
# ==========================================

def registrar_usuario():

    st.subheader("Registrar trabajador")

    with st.form("nuevo_usuario"):

        nombre = st.text_input(
            "Nombre completo del trabajador"
        )

        usuario = st.text_input(
            "Nombre de usuario"
        )

        password = st.text_input(
            "Contraseña",
            type="password",
            max_chars=LONGITUD_MAXIMA,
            help="Utiliza entre 6 y 20 caracteres."
        )

        confirmar_password = st.text_input(
            "Confirmar contraseña",
            type="password",
            max_chars=LONGITUD_MAXIMA
        )

        rol = st.selectbox(
            "Nivel de acceso",
            ROLES,
            help="Selecciona las funciones que podrá utilizar el trabajador."
        )

        guardar = st.form_submit_button(
            "Registrar usuario",
            use_container_width=True
        )

    if guardar:

        if not nombre.strip() or not usuario.strip() or not password:

            st.warning("Completa todos los campos.")

        elif not validar_password(password):

            st.warning(
                "La contraseña debe tener entre 6 y 20 caracteres."
            )

        elif password != confirmar_password:

            st.error("Las contraseñas no coinciden.")

        else:

            conexion = conectar_db()
            cursor = conexion.cursor()

            try:

                password_hash = generar_password_hash(password)

                cursor.execute("""
                    INSERT INTO usuarios
                    (nombre, usuario, password, rol)
                    VALUES (%s, %s, %s, %s)
                """, (
                    nombre.strip(),
                    usuario.strip(),
                    password_hash,
                    rol
                ))

                conexion.commit()

                st.success(
                    f"El usuario {usuario.strip()} "
                    "fue registrado correctamente."
                )

                st.rerun()

            except psycopg2.IntegrityError:

                conexion.rollback()

                st.error(
                    "Ese nombre de usuario ya está registrado."
                )

            except psycopg2.Error:

                conexion.rollback()

                st.error(
                    "No se pudo registrar el usuario. "
                    "Comprueba la base de datos."
                )

            finally:

                cursor.close()
                conexion.close()


# ==========================================
# CONSULTAR USUARIOS REGISTRADOS
# ==========================================

def consultar_usuarios():

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            SELECT id, nombre, usuario, rol
            FROM usuarios
            ORDER BY nombre
        """)

        return cursor.fetchall()

    finally:

        cursor.close()
        conexion.close()


# ==========================================
# MODIFICAR EL NIVEL DE ACCESO
# ==========================================

def modificar_rol():

    st.subheader("Modificar acceso de trabajadores")

    usuarios = consultar_usuarios()

    if not usuarios:

        st.info("No hay usuarios registrados.")
        return

    opciones = {
        f"{u[1]} — Usuario: {u[2]} — Rol: {u[3]}": u
        for u in usuarios
    }

    seleccionado = st.selectbox(
        "Selecciona al trabajador",
        list(opciones.keys())
    )

    trabajador = opciones[seleccionado]

    id_usuario = trabajador[0]
    rol_actual = trabajador[3]

    if rol_actual not in ROLES:
        st.error("El rol registrado no es válido.")
        return

    with st.form("modificar_rol"):

        nuevo_rol = st.selectbox(
            "Nuevo nivel de acceso",
            ROLES,
            index=ROLES.index(rol_actual)
        )

        guardar = st.form_submit_button(
            "Guardar cambios",
            use_container_width=True
        )

    if guardar:

        conexion = conectar_db()
        cursor = conexion.cursor()

        try:

            if rol_actual == "Administrador" and nuevo_rol != "Administrador":

                cursor.execute("""
                    SELECT COUNT(*)
                    FROM usuarios
                    WHERE rol = 'Administrador'
                """)

                total_administradores = cursor.fetchone()[0]

                if total_administradores <= 1:

                    st.error(
                        "No puedes quitar el acceso al único administrador."
                    )
                    return

            cursor.execute("""
                UPDATE usuarios
                SET rol = %s
                WHERE id = %s
            """, (nuevo_rol, id_usuario))

            conexion.commit()

            if trabajador[2] == st.session_state.get("usuario"):

                st.session_state["rol"] = nuevo_rol

            st.success(
                f"El acceso de {trabajador[1]} fue actualizado."
            )

            st.rerun()

        except psycopg2.Error:

            conexion.rollback()

            st.error(
                "No se pudo modificar el acceso del trabajador."
            )

        finally:

            cursor.close()
            conexion.close()


# ==========================================
# MOSTRAR ADMINISTRACIÓN DE USUARIOS
# ==========================================

def mostrar_usuarios():

    exigir_administrador()

    st.title("Administración de usuarios")

    st.write(
        "Registra trabajadores y administra los niveles de acceso "
        "al sistema Farmacia Liebe."
    )

    pestaña1, pestaña2 = st.tabs([
        "Registrar trabajador",
        "Administrar accesos"
    ])

    with pestaña1:

        registrar_usuario()

    with pestaña2:

        modificar_rol()

    st.divider()

    st.subheader("Trabajadores registrados")

    usuarios = consultar_usuarios()

    if usuarios:

        for trabajador in usuarios:

            st.write(
                f"**{trabajador[1]}** | "
                f"Usuario: `{trabajador[2]}` | "
                f"Acceso: **{trabajador[3]}**"
            )

    else:

        st.info("No hay trabajadores registrados.")