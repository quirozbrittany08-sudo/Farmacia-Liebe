import streamlit as st
import sqlite3
import hashlib


# ==========================================
# CONEXIÓN A LA BASE DE DATOS
# ==========================================

def conectar():
    return sqlite3.connect("farmacia.db")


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
        st.error("No tienes autorización para acceder a este módulo.")
        st.stop()


# ==========================================
# CREAR TABLA DE USUARIOS
# ==========================================

def crear_tabla_usuarios():

    conexion = conectar()
    cursor = conexion.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            usuario TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            rol TEXT NOT NULL
        )
    """)

    conexion.commit()

    cursor.execute("SELECT id FROM usuarios LIMIT 1")
    existe = cursor.fetchone()

    if not existe:

        password = hashlib.sha256(
            "Liebe2026*".encode()
        ).hexdigest()

        cursor.execute("""
            INSERT INTO usuarios
            (nombre, usuario, password, rol)
            VALUES (?, ?, ?, ?)
        """, (
            "Administrador",
            "admin",
            password,
            "Administrador"
        ))

        conexion.commit()

    conexion.close()


# ==========================================
# VERIFICAR INICIO DE SESIÓN
# ==========================================

def verificar_acceso(usuario, password):

    conexion = conectar()
    cursor = conexion.cursor()

    password_hash = hashlib.sha256(
        password.encode()
    ).hexdigest()

    cursor.execute("""
        SELECT nombre, usuario, rol
        FROM usuarios
        WHERE usuario = ? AND password = ?
    """, (usuario.strip(), password_hash))

    resultado = cursor.fetchone()

    conexion.close()

    return resultado


# ==========================================
# PANTALLA DE INICIO DE SESIÓN
# ==========================================

def mostrar_login():

    crear_tabla_usuarios()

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
            type="password"
        )

        confirmar_password = st.text_input(
            "Confirmar contraseña",
            type="password"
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

        elif len(password) < 8:

            st.warning(
                "La contraseña debe tener al menos 8 caracteres."
            )

        elif password != confirmar_password:

            st.error("Las contraseñas no coinciden.")

        else:

            conexion = conectar()
            cursor = conexion.cursor()

            try:

                password_hash = hashlib.sha256(
                    password.encode()
                ).hexdigest()

                cursor.execute("""
                    INSERT INTO usuarios
                    (nombre, usuario, password, rol)
                    VALUES (?, ?, ?, ?)
                """, (
                    nombre.strip(),
                    usuario.strip(),
                    password_hash,
                    rol
                ))

                conexion.commit()

                st.success(
                    f"El usuario {usuario} fue registrado correctamente."
                )

                st.rerun()

            except sqlite3.IntegrityError:

                st.error(
                    "Ese nombre de usuario ya está registrado."
                )

            finally:

                conexion.close()


# ==========================================
# CONSULTAR USUARIOS REGISTRADOS
# ==========================================

def consultar_usuarios():

    conexion = conectar()

    usuarios = conexion.execute("""
        SELECT id, nombre, usuario, rol
        FROM usuarios
        ORDER BY nombre
    """).fetchall()

    conexion.close()

    return usuarios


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

        conexion = conectar()
        cursor = conexion.cursor()

        cursor.execute("""
            UPDATE usuarios
            SET rol = ?
            WHERE id = ?
        """, (nuevo_rol, id_usuario))

        conexion.commit()
        conexion.close()

        # Actualizar el rol de la sesión si es el usuario actual
        if trabajador[2] == st.session_state.get("usuario"):

            st.session_state["rol"] = nuevo_rol

        st.success(
            f"El acceso de {trabajador[1]} fue actualizado."
        )

        st.rerun()


# ==========================================
# MOSTRAR ADMINISTRACIÓN DE USUARIOS
# ==========================================

def mostrar_usuarios():

    crear_tabla_usuarios()

    exigir_permiso("Usuarios")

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