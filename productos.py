import streamlit as st
import psycopg2
from datetime import date

from database import conectar_db
from streamlit_qrcode_scanner import qrcode_scanner


# ==========================================
# CATEGORÍAS FARMACOLÓGICAS
# ==========================================

CATEGORIAS = [
    "Analgésicos",
    "Anestésicos",
    "Antiácidos",
    "Antiagregantes plaquetarios",
    "Antihelmínticos",
    "Antialérgicos",
    "Antianémicos",
    "Antianginosos",
    "Antiarrítmicos",
    "Antibacterianos",
    "Antibióticos",
    "Anticoagulantes",
    "Anticonceptivos",
    "Anticonvulsivos",
    "Antidepresivos",
    "Antidiabéticos",
    "Antidiarreicos",
    "Antieméticos",
    "Antiespasmódicos",
    "Antifúngicos",
    "Antiinflamatorios",
    "Antimaláricos",
    "Antimigrañosos",
    "Antimicóticos",
    "Antineoplásicos",
    "Antiparasitarios",
    "Antipiréticos",
    "Antipsicóticos",
    "Antisépticos y desinfectantes",
    "Antitusivos",
    "Antivirales",
    "Broncodilatadores",
    "Cardiovasculares",
    "Corticoides",
    "Dermatológicos",
    "Diuréticos",
    "Gastrointestinales",
    "Ginecológicos",
    "Hematológicos",
    "Hepatoprotectores",
    "Hipertensión arterial",
    "Hipolipemiantes",
    "Hormonas",
    "Inmunológicos",
    "Laxantes",
    "Mucolíticos y expectorantes",
    "Oftálmicos",
    "Otológicos",
    "Relajantes musculares",
    "Respiratorios",
    "Sedantes",
    "Suplementos nutricionales",
    "Urológicos",
    "Vacunas",
    "Vitaminas",
    "Otros"
]

CATEGORIA_PERSONALIZADA = "Otra categoría (escribir)"


# ==========================================
# OBTENER CATEGORÍAS GUARDADAS EN LA BD
# ==========================================

def obtener_categorias_disponibles():

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            SELECT DISTINCT categoria
            FROM productos
            WHERE categoria IS NOT NULL
              AND TRIM(categoria) <> ''
            ORDER BY categoria ASC
        """)

        categorias_bd = [
            fila[0]
            for fila in cursor.fetchall()
            if fila[0] != CATEGORIA_PERSONALIZADA
        ]

        categorias_finales = list(dict.fromkeys(
            CATEGORIAS + categorias_bd
        ))

        return categorias_finales

    finally:

        cursor.close()
        conexion.close()


# ==========================================
# CARGAR DATOS PARA EDITAR
# ==========================================

def cargar_datos_edicion(producto_id):

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            SELECT codigo, codigo_barras, nombre, categoria,
                   precio, cantidad, vencimiento
            FROM productos
            WHERE id = %s
        """, (producto_id,))

        producto = cursor.fetchone()

        if producto:

            st.session_state["edit_codigo"] = producto[0]
            st.session_state["edit_barra"] = producto[1] or ""
            st.session_state["edit_nombre"] = producto[2]

            categoria_actual = producto[3] or "Otros"

            st.session_state["edit_categoria_selector"] = categoria_actual
            st.session_state["edit_categoria_personalizada"] = ""

            st.session_state["edit_precio"] = float(producto[4])
            st.session_state["edit_cantidad"] = int(producto[5])

            try:

                st.session_state["edit_vencimiento"] = date.fromisoformat(
                    str(producto[6])[:10]
                )

            except (ValueError, TypeError):

                st.session_state["edit_vencimiento"] = date.today()

            st.session_state["producto_cargado"] = producto_id

    finally:

        cursor.close()
        conexion.close()


# ==========================================
# ELIMINAR PRODUCTO CONSERVANDO HISTORIAL
# ==========================================

def eliminar_producto(producto_id):

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            SELECT codigo, nombre
            FROM productos
            WHERE id = %s
        """, (producto_id,))

        producto = cursor.fetchone()

        if not producto:

            st.error("El medicamento ya no existe.")
            return

        codigo = producto[0]
        nombre = producto[1]

        cursor.execute("""
            SELECT COUNT(*)
            FROM ventas
            WHERE codigo = %s
        """, (codigo,))

        cantidad_ventas = cursor.fetchone()[0]

        cursor.execute("""
            DELETE FROM productos
            WHERE id = %s
        """, (producto_id,))

        if cursor.rowcount != 1:

            conexion.rollback()

            st.error("No se encontró el medicamento seleccionado.")
            return

        conexion.commit()

        if st.session_state.get("editar_id") == producto_id:
            st.session_state["editar_id"] = None

        if st.session_state.get("confirmar_eliminar") == producto_id:
            st.session_state["confirmar_eliminar"] = None

        if st.session_state.get("producto_cargado") == producto_id:
            st.session_state["producto_cargado"] = None

        if cantidad_ventas > 0:

            st.success(
                f"{nombre} fue eliminado del inventario. "
                f"Se conservaron {cantidad_ventas} registros de ventas "
                "y sus facturas."
            )

        else:

            st.success(
                f"{nombre} fue eliminado correctamente."
            )

        st.rerun()

    except psycopg2.Error as error:

        conexion.rollback()

        st.error(
            "No se pudo eliminar el medicamento. "
            f"Detalle: {error}"
        )

    finally:

        cursor.close()
        conexion.close()


# ==========================================
# OBTENER CATEGORÍA SELECCIONADA
# ==========================================

def obtener_categoria(seleccion, personalizada):

    if seleccion == CATEGORIA_PERSONALIZADA:

        return personalizada.strip()

    return seleccion.strip()


# ==========================================
# MÓDULO PRINCIPAL
# ==========================================

def mostrar_productos():

    st.title("💊 Gestión de medicamentos")

    st.write(
        "Farmacia Liebe - Administración de inventario"
    )

    categorias_disponibles = obtener_categorias_disponibles()

    # ======================================
    # 1. REGISTRAR MEDICAMENTO
    # ======================================

    st.divider()

    st.header("1. Registrar nuevo medicamento")

    if "nuevo_codigo_barras" not in st.session_state:
        st.session_state["nuevo_codigo_barras"] = ""

    if "nuevo_ultimo_codigo" not in st.session_state:
        st.session_state["nuevo_ultimo_codigo"] = None

    st.write(
        "📷 Escanea el código de barras del medicamento"
    )

    codigo_nuevo_leido = qrcode_scanner(
        key="scanner_productos_nuevos"
    )

    if codigo_nuevo_leido:

        codigo_detectado = str(
            codigo_nuevo_leido
        ).strip()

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
                "Categoría del medicamento",
                categorias_disponibles + [CATEGORIA_PERSONALIZADA],
                help="Selecciona la categoría farmacológica correspondiente."
            )

            nueva_categoria_personalizada = st.text_input(
                "Escribir categoría personalizada",
                placeholder="Ejemplo: Dermatología, Pediatría...",
                help="Completa este campo si elegiste Otra categoría."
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

        categoria_final = obtener_categoria(
            nueva_categoria,
            nueva_categoria_personalizada
        )

        if not nuevo_codigo.strip() or not nuevo_nombre.strip():

            st.error(
                "Debes ingresar el código interno y el nombre."
            )

        elif not categoria_final:

            st.error(
                "Debes escribir el nombre de la categoría personalizada."
            )

        elif nuevo_precio <= 0:

            st.error(
                "El precio debe ser mayor que cero."
            )

        elif nuevo_vencimiento <= date.today():

            st.error(
                "La fecha de vencimiento debe ser futura."
            )

        else:

            conexion = conectar_db()
            cursor = conexion.cursor()

            try:

                cursor.execute("""
                    INSERT INTO productos (
                        codigo,
                        nombre,
                        categoria,
                        precio,
                        cantidad,
                        vencimiento,
                        codigo_barras
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (
                    nuevo_codigo.strip(),
                    nuevo_nombre.strip(),
                    categoria_final,
                    nuevo_precio,
                    nueva_cantidad,
                    nuevo_vencimiento.strftime("%Y-%m-%d"),
                    nuevo_barra.strip() or None
                ))

                conexion.commit()

                st.success(
                    f"Medicamento {nuevo_nombre} registrado "
                    f"correctamente en la categoría {categoria_final}."
                )

                st.rerun()

            except psycopg2.IntegrityError:

                conexion.rollback()

                st.error(
                    "El código interno o código de barras ya existe."
                )

            except psycopg2.Error as error:

                conexion.rollback()

                st.error(
                    f"Error al registrar: {error}"
                )

            finally:

                cursor.close()
                conexion.close()

    # ======================================
    # 2. LISTA DE PRODUCTOS
    # ======================================

    st.divider()

    st.header("2. Administrar medicamentos")

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            SELECT
                id,
                codigo,
                codigo_barras,
                nombre,
                categoria,
                precio,
                cantidad,
                vencimiento
            FROM productos
            ORDER BY nombre ASC
        """)

        productos = cursor.fetchall()

    finally:

        cursor.close()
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
            categoria = producto[4] or "Sin categoría"
            precio = producto[5]
            cantidad = producto[6]
            vencimiento = producto[7]

            with st.container(border=True):

                col_info, col_editar, col_eliminar = st.columns(
                    [5, 1.2, 1.2]
                )

                with col_info:

                    st.markdown(
                        f"**💊 {nombre}**"
                    )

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

                # CONFIRMAR ELIMINACIÓN

                if st.session_state.get("confirmar_eliminar") == producto_id:

                    st.warning(
                        f"¿Deseas eliminar definitivamente {nombre} "
                        "del inventario? Las facturas y el historial "
                        "de ventas se conservarán."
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

        st.info(
            "Todavía no hay medicamentos registrados."
        )

    # ======================================
    # 3. FORMULARIO DE EDICIÓN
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

        st.write(
            "📷 También puedes escanear un nuevo código de barras."
        )

        codigo_editar_leido = qrcode_scanner(
            key=f"scanner_editar_{editar_id}"
        )

        if codigo_editar_leido:

            codigo_detectado = str(
                codigo_editar_leido
            ).strip()

            if codigo_detectado != st.session_state.get(
                "ultimo_codigo_editar"
            ):

                st.session_state["edit_barra"] = codigo_detectado

                st.session_state["ultimo_codigo_editar"] = codigo_detectado

                st.rerun()

        categoria_actual = st.session_state["edit_categoria_selector"]

        opciones_categoria_edicion = categorias_disponibles.copy()

        if (
            categoria_actual not in opciones_categoria_edicion
            and categoria_actual != CATEGORIA_PERSONALIZADA
        ):

            opciones_categoria_edicion.append(categoria_actual)

        opciones_categoria_edicion.append(
            CATEGORIA_PERSONALIZADA
        )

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
                    "Categoría del medicamento",
                    opciones_categoria_edicion,
                    key="edit_categoria_selector"
                )

                editar_categoria_personalizada = st.text_input(
                    "Escribir categoría personalizada",
                    key="edit_categoria_personalizada",
                    placeholder="Ejemplo: Dermatología, Pediatría...",
                    help="Completa este campo si elegiste Otra categoría."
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

            categoria_final = obtener_categoria(
                editar_categoria,
                editar_categoria_personalizada
            )

            if not editar_codigo.strip() or not editar_nombre.strip():

                st.error(
                    "El código interno y el nombre son obligatorios."
                )

            elif not categoria_final:

                st.error(
                    "Debes escribir el nombre de la categoría personalizada."
                )

            elif editar_precio <= 0:

                st.error(
                    "El precio debe ser mayor que cero."
                )

            else:

                conexion = conectar_db()
                cursor = conexion.cursor()

                try:

                    cursor.execute("""
                        UPDATE productos
                        SET
                            codigo = %s,
                            codigo_barras = %s,
                            nombre = %s,
                            categoria = %s,
                            precio = %s,
                            cantidad = %s,
                            vencimiento = %s
                        WHERE id = %s
                    """, (
                        editar_codigo.strip(),
                        editar_barra.strip() or None,
                        editar_nombre.strip(),
                        categoria_final,
                        editar_precio,
                        editar_cantidad,
                        editar_vencimiento.strftime("%Y-%m-%d"),
                        editar_id
                    ))

                    if cursor.rowcount != 1:

                        conexion.rollback()

                        st.error(
                            "No se encontró el medicamento seleccionado."
                        )

                    else:

                        conexion.commit()

                        st.success(
                            "¡Los datos del medicamento se actualizaron "
                            "correctamente!"
                        )

                        st.session_state["editar_id"] = None
                        st.session_state["producto_cargado"] = None

                        st.rerun()

                except psycopg2.IntegrityError:

                    conexion.rollback()

                    st.error(
                        "Ese código interno o código de barras "
                        "ya pertenece a otro medicamento."
                    )

                except psycopg2.Error as error:

                    conexion.rollback()

                    st.error(
                        f"Error al actualizar: {error}"
                    )

                finally:

                    cursor.close()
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

    try:

        cursor.execute("""
            SELECT
                COUNT(*),
                COALESCE(SUM(cantidad), 0)
            FROM productos
        """)

        total_productos, total_unidades = cursor.fetchone()

        cursor.execute("""
            SELECT COUNT(*)
            FROM productos
            WHERE cantidad <= 5
        """)

        bajo_inventario = cursor.fetchone()[0]

    finally:

        cursor.close()
        conexion.close()

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Medicamentos registrados",
        total_productos
    )

    col2.metric(
        "Unidades disponibles",
        total_unidades
    )

    col3.metric(
        "Stock bajo (5 o menos)",
        bajo_inventario
    )