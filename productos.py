import streamlit as st
import sqlite3
from datetime import date
from streamlit_qrcode_scanner import qrcode_scanner


# ==========================================
# CONEXIÓN A LA BASE DE DATOS
# ==========================================

def conectar_db():
    return sqlite3.connect("farmacia.db")


# ==========================================
# CREAR Y ACTUALIZAR TABLA
# ==========================================

def crear_tabla_productos():

    conexion = conectar_db()
    cursor = conexion.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE NOT NULL,
            nombre TEXT NOT NULL,
            categoria TEXT NOT NULL,
            precio REAL NOT NULL,
            cantidad INTEGER NOT NULL,
            vencimiento TEXT NOT NULL
        )
    """)

    cursor.execute("PRAGMA table_info(productos)")
    columnas = [c[1] for c in cursor.fetchall()]

    if "codigo_barras" not in columnas:
        cursor.execute("""
            ALTER TABLE productos
            ADD COLUMN codigo_barras TEXT
        """)

    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS indice_codigo_barras
        ON productos(codigo_barras)
        WHERE codigo_barras IS NOT NULL
        AND codigo_barras != ''
    """)

    conexion.commit()
    conexion.close()


# ==========================================
# CARGAR DATOS PARA EDITAR
# ==========================================

def cargar_datos_edicion(producto_id):

    conexion = conectar_db()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT codigo, codigo_barras, nombre, categoria,
               precio, cantidad, vencimiento
        FROM productos
        WHERE id = ?
    """, (producto_id,))

    producto = cursor.fetchone()
    conexion.close()

    if producto:

        st.session_state["edit_codigo"] = producto[0]
        st.session_state["edit_barra"] = producto[1] or ""
        st.session_state["edit_nombre"] = producto[2]
        st.session_state["edit_categoria"] = producto[3]
        st.session_state["edit_precio"] = float(producto[4])
        st.session_state["edit_cantidad"] = int(producto[5])

        try:
            st.session_state["edit_vencimiento"] = date.fromisoformat(
                producto[6]
            )
        except (ValueError, TypeError):
            st.session_state["edit_vencimiento"] = date.today()

        st.session_state["producto_cargado"] = producto_id


# ==========================================
# ELIMINAR PRODUCTO CON PROTECCIÓN
# ==========================================

def eliminar_producto(producto_id):

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            SELECT codigo, nombre
            FROM productos
            WHERE id = ?
        """, (producto_id,))

        producto = cursor.fetchone()

        if not producto:
            st.error("El medicamento ya no existe.")
            return

        codigo = producto[0]
        nombre = producto[1]

        # Comprobar si existe historial de ventas
        cursor.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'ventas'
        """)

        existe_ventas = cursor.fetchone()

        if existe_ventas:

            cursor.execute("PRAGMA table_info(ventas)")
            columnas_ventas = [
                columna[1] for columna in cursor.fetchall()
            ]

            if "codigo" in columnas_ventas:

                cursor.execute("""
                    SELECT COUNT(*)
                    FROM ventas
                    WHERE codigo = ?
                """, (codigo,))

                cantidad_ventas = cursor.fetchone()[0]

                if cantidad_ventas > 0:

                    st.error(
                        f"No se puede eliminar {nombre} porque "
                        "tiene ventas registradas. "
                        "Se debe conservar su historial."
                    )
                    return

        cursor.execute("""
            DELETE FROM productos
            WHERE id = ?
        """, (producto_id,))

        conexion.commit()

        st.success(f"{nombre} fue eliminado correctamente.")

        if st.session_state.get("editar_id") == producto_id:
            st.session_state["editar_id"] = None

        if st.session_state.get("confirmar_eliminar") == producto_id:
            st.session_state["confirmar_eliminar"] = None

        if st.session_state.get("producto_cargado") == producto_id:
            st.session_state["producto_cargado"] = None

        st.rerun()

    except sqlite3.Error as error:
        st.error(f"No se pudo eliminar el medicamento: {error}")

    finally:
        conexion.close()


# ==========================================
# MÓDULO PRINCIPAL
# ==========================================

def mostrar_productos():

    crear_tabla_productos()

    st.title("💊 Gestión de medicamentos")
    st.write("Farmacia Liebe - Administración de inventario")

    categorias = [
        "Analgésicos",
        "Antibióticos",
        "Antiinflamatorios",
        "Vitaminas",
        "Antigripales",
        "Antialérgicos",
        "Otros"
    ]

    # ======================================
    # 1. REGISTRAR MEDICAMENTO
    # ======================================

    st.divider()
    st.header("1. Registrar nuevo medicamento")

    if "nuevo_codigo_barras" not in st.session_state:
        st.session_state["nuevo_codigo_barras"] = ""

    if "nuevo_ultimo_codigo" not in st.session_state:
        st.session_state["nuevo_ultimo_codigo"] = None

    st.write("📷 Escanea el código de barras del medicamento")

    codigo_nuevo_leido = qrcode_scanner(
        key="scanner_productos_nuevos"
    )

    if codigo_nuevo_leido:

        codigo_detectado = str(codigo_nuevo_leido).strip()

        if codigo_detectado != st.session_state["nuevo_ultimo_codigo"]:

            st.session_state["nuevo_codigo_barras"] = codigo_detectado
            st.session_state["nuevo_ultimo_codigo"] = codigo_detectado

    with st.form("formulario_productos"):

        col1, col2 = st.columns(2)

        with col1:

            nuevo_codigo = st.text_input(
                "Código interno",
                placeholder="Ejemplo: MED001"
            )

            nuevo_barra = st.text_input(
                "Código de barras",
                key="nuevo_codigo_barras"
            )

            nuevo_nombre = st.text_input(
                "Nombre del medicamento"
            )

            nueva_categoria = st.selectbox(
                "Categoría",
                categorias
            )

        with col2:

            nuevo_precio = st.number_input(
                "Precio de venta (C$)",
                min_value=0.0,
                value=0.0,
                step=1.0
            )

            nueva_cantidad = st.number_input(
                "Cantidad disponible",
                min_value=0,
                value=0,
                step=1
            )

            nuevo_vencimiento = st.date_input(
                "Fecha de vencimiento",
                value=date.today()
            )

        guardar = st.form_submit_button(
            "💾 GUARDAR MEDICAMENTO",
            use_container_width=True
        )

    if guardar:

        if not nuevo_codigo.strip() or not nuevo_nombre.strip():

            st.error("Debes ingresar el código interno y el nombre.")

        elif nuevo_precio <= 0:

            st.error("El precio debe ser mayor que cero.")

        elif nuevo_vencimiento <= date.today():

            st.error("La fecha de vencimiento debe ser futura.")

        else:

            conexion = conectar_db()
            cursor = conexion.cursor()

            try:

                cursor.execute("""
                    INSERT INTO productos (
                        codigo, nombre, categoria, precio,
                        cantidad, vencimiento, codigo_barras
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    nuevo_codigo.strip(),
                    nuevo_nombre.strip(),
                    nueva_categoria,
                    nuevo_precio,
                    nueva_cantidad,
                    nuevo_vencimiento.strftime("%Y-%m-%d"),
                    nuevo_barra.strip() or None
                ))

                conexion.commit()

                st.success(
                    f"Medicamento {nuevo_nombre} registrado correctamente."
                )

                st.rerun()

            except sqlite3.IntegrityError:

                st.error(
                    "El código interno o código de barras ya existe."
                )

            except sqlite3.Error as error:

                st.error(f"Error al registrar: {error}")

            finally:
                conexion.close()

    # ======================================
    # 2. LISTA DE PRODUCTOS CON ACCIONES
    # ======================================

    st.divider()
    st.header("2. Administrar medicamentos")

    conexion = conectar_db()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT id, codigo, codigo_barras, nombre, categoria,
               precio, cantidad, vencimiento
        FROM productos
        ORDER BY nombre ASC
    """)

    productos = cursor.fetchall()
    conexion.close()

    if productos:

        st.write(
            "Cada medicamento tiene sus propios botones "
            "para editar o eliminar."
        )

        for producto in productos:

            producto_id = producto[0]
            codigo = producto[1]
            codigo_barras = producto[2] or "Sin código de barras"
            nombre = producto[3]
            categoria = producto[4]
            precio = producto[5]
            cantidad = producto[6]
            vencimiento = producto[7]

            with st.container(border=True):

                col_info, col_editar, col_eliminar = st.columns(
                    [5, 1.2, 1.2]
                )

                with col_info:

                    st.markdown(f"**💊 {nombre}**")

                    st.caption(
                        f"Código interno: {codigo} | "
                        f"Código de barras: {codigo_barras}"
                    )

                    st.write(
                        f"**Categoría:** {categoria}  \n"
                        f"**Precio:** C$ {precio:,.2f}  \n"
                        f"**Cantidad:** {cantidad}  \n"
                        f"**Vencimiento:** {vencimiento}"
                    )

                with col_editar:

                    if st.button(
                        "✏️ Editar",
                        key=f"editar_{producto_id}",
                        use_container_width=True
                    ):

                        st.session_state["editar_id"] = producto_id
                        st.session_state["producto_cargado"] = None
                        st.rerun()

                with col_eliminar:

                    if st.button(
                        "🗑️ Eliminar",
                        key=f"eliminar_{producto_id}",
                        use_container_width=True
                    ):

                        st.session_state["confirmar_eliminar"] = producto_id
                        st.rerun()

                # Confirmación de eliminación

                if st.session_state.get("confirmar_eliminar") == producto_id:

                    st.warning(
                        f"¿Estás segura de que deseas eliminar "
                        f"{nombre}?"
                    )

                    col_si, col_no = st.columns(2)

                    with col_si:

                        if st.button(
                            "Sí, eliminar",
                            key=f"confirmar_{producto_id}",
                            type="primary",
                            use_container_width=True
                        ):

                            eliminar_producto(producto_id)

                    with col_no:

                        if st.button(
                            "Cancelar",
                            key=f"cancelar_{producto_id}",
                            use_container_width=True
                        ):

                            st.session_state["confirmar_eliminar"] = None
                            st.rerun()

    else:

        st.info("Todavía no hay medicamentos registrados.")

    # ======================================
    # 3. FORMULARIO COMPLETO DE EDICIÓN
    # ======================================

    editar_id = st.session_state.get("editar_id")

    if editar_id is not None:

        st.divider()
        st.header("3. Editar producto seleccionado")

        if st.session_state.get("producto_cargado") != editar_id:

            cargar_datos_edicion(editar_id)

        st.info(
            "Modifica los campos que necesites y después "
            "pulsa GUARDAR CAMBIOS."
        )

        st.write("📷 También puedes escanear un nuevo código de barras.")

        codigo_editar_leido = qrcode_scanner(
            key=f"scanner_editar_{editar_id}"
        )

        if codigo_editar_leido:

            codigo_detectado = str(codigo_editar_leido).strip()

            if codigo_detectado != st.session_state.get(
                "ultimo_codigo_editar"
            ):

                st.session_state["edit_barra"] = codigo_detectado
                st.session_state["ultimo_codigo_editar"] = codigo_detectado
                st.rerun()

        categoria_actual = st.session_state["edit_categoria"]

        opciones_categoria = categorias.copy()

        if categoria_actual not in opciones_categoria:
            opciones_categoria.append(categoria_actual)

        with st.form("formulario_editar_producto"):

            col1, col2 = st.columns(2)

            with col1:

                editar_codigo = st.text_input(
                    "Código interno",
                    key="edit_codigo"
                )

                editar_barra = st.text_input(
                    "Código de barras",
                    key="edit_barra"
                )

                editar_nombre = st.text_input(
                    "Nombre del medicamento",
                    key="edit_nombre"
                )

                editar_categoria = st.selectbox(
                    "Categoría",
                    opciones_categoria,
                    key="edit_categoria"
                )

            with col2:

                editar_precio = st.number_input(
                    "Precio de venta (C$)",
                    min_value=0.0,
                    step=1.0,
                    key="edit_precio"
                )

                editar_cantidad = st.number_input(
                    "Cantidad disponible",
                    min_value=0,
                    step=1,
                    key="edit_cantidad"
                )

                editar_vencimiento = st.date_input(
                    "Fecha de vencimiento",
                    key="edit_vencimiento"
                )

            guardar_cambios = st.form_submit_button(
                "💾 GUARDAR CAMBIOS",
                use_container_width=True
            )

        col_guardar, col_cancelar = st.columns(2)

        if guardar_cambios:

            if not editar_codigo.strip() or not editar_nombre.strip():

                st.error("El código interno y el nombre son obligatorios.")

            elif editar_precio <= 0:

                st.error("El precio debe ser mayor que cero.")

            else:

                conexion = conectar_db()
                cursor = conexion.cursor()

                try:

                    cursor.execute("""
                        UPDATE productos
                        SET codigo = ?,
                            codigo_barras = ?,
                            nombre = ?,
                            categoria = ?,
                            precio = ?,
                            cantidad = ?,
                            vencimiento = ?
                        WHERE id = ?
                    """, (
                        editar_codigo.strip(),
                        editar_barra.strip() or None,
                        editar_nombre.strip(),
                        editar_categoria,
                        editar_precio,
                        editar_cantidad,
                        editar_vencimiento.strftime("%Y-%m-%d"),
                        editar_id
                    ))

                    conexion.commit()

                    st.success(
                        "¡Todos los datos del medicamento "
                        "se actualizaron correctamente!"
                    )

                    st.session_state["editar_id"] = None
                    st.session_state["producto_cargado"] = None
                    st.rerun()

                except sqlite3.IntegrityError:

                    st.error(
                        "Ese código interno o código de barras "
                        "ya pertenece a otro medicamento."
                    )

                except sqlite3.Error as error:

                    st.error(f"Error al actualizar: {error}")

                finally:
                    conexion.close()

        with col_cancelar:

            if st.button(
                "Cancelar edición",
                use_container_width=True
            ):

                st.session_state["editar_id"] = None
                st.session_state["producto_cargado"] = None
                st.rerun()

    # ======================================
    # 4. RESUMEN DEL INVENTARIO
    # ======================================

    st.divider()
    st.header("4. Resumen del inventario")

    conexion = conectar_db()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT COUNT(*), COALESCE(SUM(cantidad), 0)
        FROM productos
    """)

    total_productos, total_unidades = cursor.fetchone()

    cursor.execute("""
        SELECT COUNT(*)
        FROM productos
        WHERE cantidad <= 5
    """)

    bajo_inventario = cursor.fetchone()[0]

    conexion.close()

    col1, col2, col3 = st.columns(3)

    col1.metric("Medicamentos registrados", total_productos)
    col2.metric("Unidades disponibles", total_unidades)
    col3.metric("Stock bajo (5 o menos)", bajo_inventario)