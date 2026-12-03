import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime, date
from io import BytesIO

from streamlit_qrcode_scanner import qrcode_scanner

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)


# ==========================================
# CONEXIÓN A LA BASE DE DATOS
# ==========================================

def conectar_db():
    return sqlite3.connect("farmacia.db")


# ==========================================
# ESTADO DE VENCIMIENTO
# ==========================================

def estado_vencimiento(fecha_vencimiento):

    try:
        if not fecha_vencimiento:
            return "⚪ SIN FECHA", "normal", None

        fecha = date.fromisoformat(str(fecha_vencimiento))
        dias = (fecha - date.today()).days

        if dias < 0:
            return "🔴 VENCIDO", "danger", dias

        elif dias <= 30:
            return "🟠 PRÓXIMO A VENCER", "warning", dias

        else:
            return "🟢 VIGENTE", "success", dias

    except (ValueError, TypeError):
        return "⚪ FECHA NO VÁLIDA", "normal", None


def mostrar_alerta_vencimiento(fecha_vencimiento):

    estado, tipo, dias = estado_vencimiento(fecha_vencimiento)

    if tipo == "danger":
        st.error(f"{estado} — Este medicamento no se puede vender.")

    elif tipo == "warning":
        st.warning(
            f"{estado} — "
            f"Quedan {dias} días para su vencimiento. "
            "Priorizar su venta."
        )

    elif tipo == "success":
        st.success(f"{estado} — Quedan {dias} días para vencer.")

    else:
        st.info(estado)


# ==========================================
# CREAR TABLAS Y ACTUALIZAR BASE DE DATOS
# ==========================================

def preparar_base_datos():

    conexion = conectar_db()
    cursor = conexion.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT,
            codigo TEXT,
            nombre TEXT,
            cantidad INTEGER,
            precio_unitario REAL,
            total REAL,
            factura_id TEXT
        )
    """)

    columnas = [
        columna[1]
        for columna in cursor.execute(
            "PRAGMA table_info(ventas)"
        ).fetchall()
    ]

    if "factura_id" not in columnas:
        cursor.execute("""
            ALTER TABLE ventas ADD COLUMN factura_id TEXT
        """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS facturas (
            factura_id TEXT PRIMARY KEY,
            fecha TEXT NOT NULL,
            cliente TEXT,
            metodo_pago TEXT NOT NULL,
            subtotal REAL NOT NULL,
            descuento REAL NOT NULL,
            total REAL NOT NULL,
            recibido REAL NOT NULL,
            cambio REAL NOT NULL
        )
    """)

    conexion.commit()
    conexion.close()


# ==========================================
# GENERAR DOCUMENTO PDF
# ==========================================

def generar_pdf(factura):

    archivo = BytesIO()

    documento = SimpleDocTemplate(
        archivo,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=35,
        bottomMargin=35
    )

    estilos = getSampleStyleSheet()

    titulo = ParagraphStyle(
        "TituloLiebe",
        parent=estilos["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#243B64"),
        spaceAfter=5
    )

    subtitulo = ParagraphStyle(
        "SubtituloLiebe",
        parent=estilos["Normal"],
        fontSize=10,
        alignment=TA_CENTER,
        spaceAfter=12
    )

    normal = ParagraphStyle(
        "NormalLiebe",
        parent=estilos["Normal"],
        fontSize=9,
        leading=13
    )

    elementos = []

    elementos.append(Paragraph("FARMACIA LIEBE", titulo))
    elementos.append(
        Paragraph("FACTURA DE VENTA", subtitulo)
    )

    elementos.append(Paragraph(
        f"<b>Número de factura:</b> {factura['numero']}",
        normal
    ))

    elementos.append(Paragraph(
        f"<b>Fecha:</b> {factura['fecha']}",
        normal
    ))

    cliente = factura["cliente"] or "Cliente general"

    elementos.append(Paragraph(
        f"<b>Cliente:</b> {cliente}",
        normal
    ))

    elementos.append(Paragraph(
        f"<b>Forma de pago:</b> {factura['metodo_pago']}",
        normal
    ))

    elementos.append(Spacer(1, 15))

    datos = [[
        "Código",
        "Medicamento",
        "Cant.",
        "Precio",
        "Subtotal"
    ]]

    for item in factura["productos"]:

        subtotal_item = item["precio"] * item["cantidad"]

        datos.append([
            item["codigo"],
            item["nombre"],
            str(item["cantidad"]),
            f"C$ {item['precio']:.2f}",
            f"C$ {subtotal_item:.2f}"
        ])

    tabla = Table(
        datos,
        colWidths=[65, 190, 40, 80, 90],
        repeatRows=1
    )

    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0),
         colors.HexColor("#243B64")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#F2F4F8")]),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7)
    ]))

    elementos.append(tabla)
    elementos.append(Spacer(1, 18))

    resumen = [
        ["Subtotal:", f"C$ {factura['subtotal']:.2f}"],
        ["Descuento:", f"C$ {factura['descuento']:.2f}"],
        ["TOTAL:", f"C$ {factura['total']:.2f}"]
    ]

    if factura["metodo_pago"] == "Efectivo":
        resumen.append([
            "Recibido:",
            f"C$ {factura['recibido']:.2f}"
        ])
        resumen.append([
            "Cambio:",
            f"C$ {factura['cambio']:.2f}"
        ])

    tabla_resumen = Table(
        resumen,
        colWidths=[390, 100],
        hAlign="RIGHT"
    )

    tabla_resumen.setStyle(TableStyle([
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, 2), (-1, 2),
         colors.HexColor("#243B64")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6)
    ]))

    elementos.append(tabla_resumen)
    elementos.append(Spacer(1, 30))

    elementos.append(Paragraph(
        "¡Gracias por su compra!",
        ParagraphStyle(
            "Gracias",
            parent=normal,
            alignment=TA_CENTER,
            fontSize=11,
            textColor=colors.HexColor("#243B64")
        )
    ))

    documento.build(elementos)

    archivo.seek(0)

    return archivo.getvalue()


# ==========================================
# MOSTRAR FACTURA
# ==========================================

def mostrar_factura(factura):

    st.divider()
    st.subheader("Factura generada")

    st.markdown(
        "### FARMACIA LIEBE\n"
        "**FACTURA DE VENTA**"
    )

    st.write("**Número:**", factura["numero"])
    st.write("**Fecha:**", factura["fecha"])
    st.write(
        "**Cliente:**",
        factura["cliente"] or "Cliente general"
    )
    st.write("**Forma de pago:**", factura["metodo_pago"])

    detalle = []

    for item in factura["productos"]:

        detalle.append({
            "Código": item["codigo"],
            "Medicamento": item["nombre"],
            "Cantidad": item["cantidad"],
            "Precio": f"C$ {item['precio']:.2f}",
            "Subtotal": (
                f"C$ {item['precio'] * item['cantidad']:.2f}"
            )
        })

    st.dataframe(
        pd.DataFrame(detalle),
        use_container_width=True,
        hide_index=True
    )

    st.write(f"**Subtotal:** C$ {factura['subtotal']:.2f}")
    st.write(f"**Descuento:** C$ {factura['descuento']:.2f}")

    st.subheader(
        f"TOTAL: C$ {factura['total']:.2f}"
    )

    if factura["metodo_pago"] == "Efectivo":

        st.write(
            f"**Dinero recibido:** C$ {factura['recibido']:.2f}"
        )

        st.write(
            f"**Cambio:** C$ {factura['cambio']:.2f}"
        )

    pdf = generar_pdf(factura)

    st.download_button(
        "📄 DESCARGAR FACTURA PDF",
        data=pdf,
        file_name=f"{factura['numero']}.pdf",
        mime="application/pdf",
        use_container_width=True
    )

    st.caption(
        "Para imprimir, descarga el PDF y ábrelo desde tu dispositivo."
    )


# ==========================================
# MÓDULO PRINCIPAL
# ==========================================

def mostrar_ventas():

    preparar_base_datos()

    st.title("🧾 Punto de Venta y Facturación")
    st.subheader("Farmacia Liebe")

    # ======================================
    # INICIALIZAR SESIÓN
    # ======================================

    if "carrito" not in st.session_state:
        st.session_state.carrito = []

    if "ultima_factura" not in st.session_state:
        st.session_state.ultima_factura = None

    if "codigo_escaneado" not in st.session_state:
        st.session_state.codigo_escaneado = ""

    # ======================================
    # ESCANEAR MEDICAMENTO
    # ======================================

    st.divider()
    st.header("1. Buscar medicamento")

    codigo_leido = qrcode_scanner(
        key="scanner_medicamentos"
    )

    if codigo_leido:

        codigo_detectado = str(codigo_leido).strip()

        if codigo_detectado != st.session_state.codigo_escaneado:

            st.session_state.codigo_escaneado = codigo_detectado
            st.rerun()

    codigo_escaneado = st.session_state.codigo_escaneado

    if codigo_escaneado:

        st.success(
            f"Código detectado: {codigo_escaneado}"
        )

        if st.button("Limpiar código escaneado"):
            st.session_state.codigo_escaneado = ""
            st.rerun()

    # ======================================
    # CONSULTAR INVENTARIO
    # ======================================

    conexion = conectar_db()
    cursor = conexion.cursor()

    productos = cursor.execute("""
        SELECT
            codigo,
            nombre,
            precio,
            cantidad,
            codigo_barras,
            vencimiento
        FROM productos
        WHERE cantidad > 0
        ORDER BY
            CASE
                WHEN date(vencimiento) IS NULL THEN 1
                ELSE 0
            END,
            date(vencimiento) ASC,
            nombre ASC
    """).fetchall()

    # ======================================
    # SELECCIONAR MEDICAMENTO
    # ======================================

    if productos:

        st.subheader("Seleccionar medicamento")

        opciones = {}

        for p in productos:

            estado, tipo, dias = estado_vencimiento(p[5])

            if tipo == "danger":
                etiqueta = f"🔴 {p[0]} - {p[1]} (VENCIDO)"

            elif tipo == "warning":
                etiqueta = f"🟠 {p[0]} - {p[1]} (PRÓXIMO A VENCER)"

            elif tipo == "success":
                etiqueta = f"🟢 {p[0]} - {p[1]} (VIGENTE)"

            else:
                etiqueta = f"⚪ {p[0]} - {p[1]} (REVISAR FECHA)"

            opciones[etiqueta] = p

        lista_opciones = list(opciones.keys())

        indice = 0

        if codigo_escaneado:

            for i, producto in enumerate(productos):

                if str(producto[4] or "").strip() == codigo_escaneado:
                    indice = i
                    break

        medicamento = st.selectbox(
            "Medicamento disponible (ordenado por vencimiento)",
            lista_opciones,
            index=indice,
            key="seleccion_medicamento_venta"
        )

        producto = opciones[medicamento]

        codigo = producto[0]
        nombre = producto[1]
        precio = float(producto[2])
        existencia = int(producto[3])
        fecha_vencimiento = producto[5]

        estado, tipo, dias = estado_vencimiento(fecha_vencimiento)

        st.write(f"**Medicamento:** {nombre}")
        st.write(f"**Código:** {codigo}")
        st.write(f"**Precio unitario:** C$ {precio:.2f}")
        st.write(f"**Existencias:** {existencia}")
        st.write(
            f"**Fecha de vencimiento:** "
            f"{fecha_vencimiento or 'No registrada'}"
        )

        mostrar_alerta_vencimiento(fecha_vencimiento)

        if codigo_escaneado:

            if str(producto[4] or "").strip() == codigo_escaneado:
                st.success("Medicamento identificado correctamente.")
            else:
                st.warning(
                    "El código escaneado no coincide con el producto "
                    "seleccionado. Verifica el medicamento."
                )

        cantidad_en_carrito = sum(
            item["cantidad"]
            for item in st.session_state.carrito
            if item["codigo"] == codigo
        )

        disponible = existencia - cantidad_en_carrito

        # Bloquear medicamentos vencidos
        if tipo == "danger":

            st.error(
                "No puedes agregar este medicamento porque está vencido."
            )

        elif tipo == "normal":

            st.error(
                "No puedes vender este medicamento hasta revisar "
                "y corregir su fecha de vencimiento."
            )

        elif disponible > 0:

            cantidad = st.number_input(
                "Cantidad a vender",
                min_value=1,
                max_value=disponible,
                value=1,
                step=1,
                key=f"cantidad_venta_{codigo}"
            )

            st.write(
                f"**Subtotal:** C$ {precio * cantidad:.2f}"
            )

            if st.button(
                "➕ AGREGAR A LA FACTURA",
                use_container_width=True
            ):

                # Comprobar nuevamente la fecha antes de agregar
                conexion_revision = conectar_db()

                revision = conexion_revision.execute("""
                    SELECT vencimiento, cantidad
                    FROM productos
                    WHERE codigo = ?
                """, (codigo,)).fetchone()

                conexion_revision.close()

                if not revision:

                    st.error("El medicamento ya no existe en el inventario.")

                else:

                    estado_actual, tipo_actual, dias_actual = (
                        estado_vencimiento(revision[0])
                    )

                    if tipo_actual != "warning" and tipo_actual != "success":

                        st.error(
                            "No se puede agregar: revisa la fecha "
                            "de vencimiento del medicamento."
                        )

                    elif revision[1] - cantidad_en_carrito < cantidad:

                        st.error("No hay suficientes existencias.")

                    else:

                        encontrado = False

                        for item in st.session_state.carrito:

                            if item["codigo"] == codigo:
                                item["cantidad"] += cantidad
                                encontrado = True
                                break

                        if not encontrado:

                            st.session_state.carrito.append({
                                "codigo": codigo,
                                "nombre": nombre,
                                "precio": precio,
                                "cantidad": cantidad
                            })

                        st.session_state.codigo_escaneado = ""
                        st.success("Medicamento agregado.")
                        st.rerun()

        else:

            st.warning(
                "No quedan existencias disponibles para agregar."
            )

    else:

        st.warning(
            "No hay medicamentos disponibles para vender."
        )

    # ======================================
    # CARRITO DE COMPRA
    # ======================================

    st.divider()
    st.header("2. Detalle de la factura")

    if st.session_state.carrito:

        total_general = 0
        detalle = []

        for item in st.session_state.carrito:

            subtotal_item = item["precio"] * item["cantidad"]
            total_general += subtotal_item

            detalle.append({
                "Código": item["codigo"],
                "Medicamento": item["nombre"],
                "Cantidad": item["cantidad"],
                "Precio": f"C$ {item['precio']:.2f}",
                "Subtotal": f"C$ {subtotal_item:.2f}"
            })

        st.dataframe(
            pd.DataFrame(detalle),
            use_container_width=True,
            hide_index=True
        )

        st.write(f"**Subtotal de productos: C$ {total_general:.2f}**")

        st.write("**Administrar productos del carrito**")

        for i, item in enumerate(st.session_state.carrito):

            col_nombre, col_quitar = st.columns([5, 1])

            with col_nombre:
                st.write(
                    f"{item['nombre']} - {item['cantidad']} unidades"
                )

            with col_quitar:

                if st.button(
                    "🗑️",
                    key=f"quitar_carrito_{i}"
                ):

                    st.session_state.carrito.pop(i)
                    st.rerun()

        # ==================================
        # DATOS DE FACTURACIÓN
        # ==================================

        st.divider()
        st.header("3. Datos de facturación")

        with st.form("formulario_facturacion"):

            cliente = st.text_input(
                "Nombre del cliente (opcional)",
                placeholder="Escribe el nombre si lo solicita"
            )

            metodo_pago = st.selectbox(
                "Forma de pago",
                ["Efectivo", "Transferencia"]
            )

            descuento = st.number_input(
                "Descuento (C$)",
                min_value=0.0,
                max_value=float(total_general),
                value=0.0,
                step=1.0
            )

            total_a_pagar = total_general - descuento

            st.write(
                f"### TOTAL A PAGAR: C$ {total_a_pagar:.2f}"
            )

            if metodo_pago == "Efectivo":

                recibido = st.number_input(
                    "Dinero recibido (C$)",
                    min_value=0.0,
                    value=0.0,
                    step=1.0
                )

                cambio = recibido - total_a_pagar

                if recibido >= total_a_pagar:

                    st.success(
                        f"Cambio: C$ {cambio:.2f}"
                    )

                else:

                    st.warning(
                        "El dinero recibido no cubre el total."
                    )

            else:

                recibido = total_a_pagar
                cambio = 0.0

                st.info(
                    "El pago se registrará como transferencia."
                )

            confirmar_venta = st.form_submit_button(
                "✅ CONFIRMAR VENTA Y GENERAR FACTURA",
                use_container_width=True
            )

        # ==================================
        # REGISTRAR FACTURA Y VENTA
        # ==================================

        if confirmar_venta:

            if descuento > total_general:

                st.error("El descuento no puede superar el subtotal.")

            elif metodo_pago == "Efectivo" and recibido < total_a_pagar:

                st.error("El dinero recibido es insuficiente.")

            else:

                conexion_venta = conectar_db()
                cursor_venta = conexion_venta.cursor()

                try:

                    fecha = datetime.now().strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )

                    factura_id = datetime.now().strftime(
                        "F-%Y%m%d-%H%M%S-%f"
                    )

                    # Revisar vencimiento y existencia de cada producto
                    for item in st.session_state.carrito:

                        datos_actuales = cursor_venta.execute("""
                            SELECT vencimiento, cantidad
                            FROM productos
                            WHERE codigo = ?
                        """, (item["codigo"],)).fetchone()

                        if not datos_actuales:

                            raise ValueError(
                                "No se encontró el medicamento "
                                + item["nombre"]
                            )

                        estado_actual, tipo_actual, dias_actual = (
                            estado_vencimiento(datos_actuales[0])
                        )

                        if tipo_actual == "danger":

                            raise ValueError(
                                "No se puede vender "
                                + item["nombre"]
                                + " porque está vencido."
                            )

                        if tipo_actual not in ("warning", "success"):

                            raise ValueError(
                                "La fecha de vencimiento de "
                                + item["nombre"]
                                + " debe revisarse."
                            )

                        if datos_actuales[1] < item["cantidad"]:

                            raise ValueError(
                                "Existencias insuficientes para "
                                + item["nombre"]
                            )

                    # Descontar inventario
                    for item in st.session_state.carrito:

                        cursor_venta.execute("""
                            UPDATE productos
                            SET cantidad = cantidad - ?
                            WHERE codigo = ?
                            AND cantidad >= ?
                        """, (
                            item["cantidad"],
                            item["codigo"],
                            item["cantidad"]
                        ))

                        if cursor_venta.rowcount == 0:

                            raise ValueError(
                                "No se pudieron actualizar las existencias "
                                + item["nombre"]
                            )

                    # Guardar datos generales de la factura
                    cursor_venta.execute("""
                        INSERT INTO facturas (
                            factura_id,
                            fecha,
                            cliente,
                            metodo_pago,
                            subtotal,
                            descuento,
                            total,
                            recibido,
                            cambio
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        factura_id,
                        fecha,
                        cliente.strip() or None,
                        metodo_pago,
                        total_general,
                        descuento,
                        total_a_pagar,
                        recibido,
                        cambio
                    ))

                    # Guardar los medicamentos vendidos
                    for item in st.session_state.carrito:

                        subtotal_item = (
                            item["precio"] * item["cantidad"]
                        )

                        cursor_venta.execute("""
                            INSERT INTO ventas (
                                fecha,
                                codigo,
                                nombre,
                                cantidad,
                                precio_unitario,
                                total,
                                factura_id
                            )
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                        """, (
                            fecha,
                            item["codigo"],
                            item["nombre"],
                            item["cantidad"],
                            item["precio"],
                            subtotal_item,
                            factura_id
                        ))

                    conexion_venta.commit()

                    factura = {
                        "numero": factura_id,
                        "fecha": fecha,
                        "cliente": cliente.strip(),
                        "metodo_pago": metodo_pago,
                        "productos": [
                            item.copy()
                            for item in st.session_state.carrito
                        ],
                        "subtotal": total_general,
                        "descuento": descuento,
                        "total": total_a_pagar,
                        "recibido": recibido,
                        "cambio": cambio
                    }

                    st.session_state.ultima_factura = factura
                    st.session_state.carrito = []

                    st.success(
                        "¡Venta registrada y factura generada correctamente!"
                    )

                    st.rerun()

                except Exception as error:

                    conexion_venta.rollback()

                    st.error(
                        f"No se pudo registrar la venta: {error}"
                    )

                finally:

                    conexion_venta.close()

        if st.button(
            "🗑️ VACIAR FACTURA",
            use_container_width=True
        ):

            st.session_state.carrito = []
            st.rerun()

    else:

        st.info(
            "Todavía no hay medicamentos agregados a la factura."
        )

    conexion.close()

    # ======================================
    # MOSTRAR ÚLTIMA FACTURA
    # ======================================

    if st.session_state.ultima_factura:

        mostrar_factura(
            st.session_state.ultima_factura
        )

    # ======================================
    # HISTORIAL DE FACTURAS
    # ======================================

    st.divider()
    st.header("4. Historial de facturación")

    conexion = conectar_db()

    historial_facturas = pd.read_sql_query("""
        SELECT
            factura_id AS 'Número de factura',
            fecha AS 'Fecha',
            COALESCE(cliente, 'Cliente general') AS 'Cliente',
            metodo_pago AS 'Forma de pago',
            subtotal AS 'Subtotal',
            descuento AS 'Descuento',
            total AS 'Total'
        FROM facturas
        ORDER BY fecha DESC
    """, conexion)

    if not historial_facturas.empty:

        st.dataframe(
            historial_facturas,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("Consultar detalle de una factura")

        numeros = historial_facturas["Número de factura"].tolist()

        factura_consultada = st.selectbox(
            "Selecciona una factura",
            numeros,
            key="factura_historial_consulta"
        )

        datos_factura = pd.read_sql_query("""
            SELECT
                codigo AS 'Código',
                nombre AS 'Medicamento',
                cantidad AS 'Cantidad',
                precio_unitario AS 'Precio unitario',
                total AS 'Subtotal'
            FROM ventas
            WHERE factura_id = ?
        """, conexion, params=(factura_consultada,))

        st.dataframe(
            datos_factura,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "Todavía no hay facturas nuevas registradas."
        )

    # ======================================
    # HISTORIAL DE VENTAS ANTERIORES
    # ======================================

    st.divider()
    st.header("5. Historial completo de ventas")

    historial_ventas = pd.read_sql_query("""
        SELECT *
        FROM ventas
        ORDER BY id DESC
    """, conexion)

    if not historial_ventas.empty:

        st.dataframe(
            historial_ventas,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("Todavía no hay ventas registradas.")

    conexion.close()