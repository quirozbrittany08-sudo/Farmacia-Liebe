import streamlit as st
import pandas as pd
from datetime import datetime, date
from io import BytesIO
from decimal import Decimal, ROUND_HALF_UP
from html import escape

from database import conectar_db
from streamlit_qrcode_scanner import qrcode_scanner

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)


# =====================================================
# FUNCIONES GENERALES
# =====================================================

def convertir_fecha(fecha):
    if not fecha:
        return None

    if isinstance(fecha, datetime):
        return fecha.date()

    if isinstance(fecha, date):
        return fecha

    try:
        return date.fromisoformat(str(fecha)[:10])
    except (ValueError, TypeError):
        return None


def estado_vencimiento(fecha_vencimiento):

    fecha = convertir_fecha(fecha_vencimiento)

    if fecha is None:
        return "normal", "Sin fecha de vencimiento"

    dias = (fecha - date.today()).days

    if dias < 0:
        return "danger", "Medicamento vencido"

    if dias <= 30:
        return "warning", f"Vence en {dias} días"

    return "success", f"Vigente hasta {fecha}"


def mostrar_alerta_vencimiento(fecha_vencimiento):

    tipo, mensaje = estado_vencimiento(fecha_vencimiento)

    if tipo == "danger":
        st.error(mensaje)
    elif tipo == "warning":
        st.warning(mensaje)
    elif tipo == "success":
        st.success(mensaje)
    else:
        st.info(mensaje)


def consultar_dataframe(consulta, parametros=None):

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:
        cursor.execute(consulta, parametros or ())
        filas = cursor.fetchall()
        columnas = [desc[0] for desc in cursor.description]

        return pd.DataFrame(filas, columns=columnas)

    finally:
        cursor.close()
        conexion.close()


def dinero(valor):
    return Decimal(str(valor)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


# =====================================================
# GENERAR FACTURA PDF
# =====================================================

def generar_pdf(factura):

    buffer = BytesIO()

    documento = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=35,
        leftMargin=35,
        topMargin=35,
        bottomMargin=35
    )

    estilos = getSampleStyleSheet()

    titulo = ParagraphStyle(
        "TituloFarmacia",
        parent=estilos["Title"],
        alignment=TA_CENTER,
        textColor=colors.HexColor("#176B55"),
        fontSize=19
    )

    elementos = []

    elementos.append(
        Paragraph("FARMACIA LIEBE", titulo)
    )

    elementos.append(
        Paragraph("Factura de venta", estilos["Heading2"])
    )

    elementos.append(Spacer(1, 10))

    elementos.append(
        Paragraph(
            f"<b>Factura:</b> {escape(str(factura['numero']))}",
            estilos["Normal"]
        )
    )

    elementos.append(
        Paragraph(
            f"<b>Fecha:</b> {escape(str(factura['fecha']))}",
            estilos["Normal"]
        )
    )

    elementos.append(
        Paragraph(
            f"<b>Cliente:</b> {escape(str(factura['cliente']))}",
            estilos["Normal"]
        )
    )

    elementos.append(
        Paragraph(
            f"<b>Método de pago:</b> "
            f"{escape(str(factura['metodo_pago']))}",
            estilos["Normal"]
        )
    )

    elementos.append(Spacer(1, 15))

    datos = [[
        "Código",
        "Medicamento",
        "Precio",
        "Cantidad",
        "Total"
    ]]

    for producto in factura["productos"]:

        datos.append([
            str(producto["codigo"]),
            str(producto["nombre"]),
            f"C$ {producto['precio']:,.2f}",
            str(producto["cantidad"]),
            f"C$ {producto['total']:,.2f}"
        ])

    tabla = Table(
        datos,
        colWidths=[65, 190, 75, 65, 85]
    )

    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0),
         colors.HexColor("#176B55")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (2, 1), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 7),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#F0F5F3")])
    ]))

    elementos.append(tabla)
    elementos.append(Spacer(1, 15))

    resumen = [
        ["Subtotal:", f"C$ {factura['subtotal']:,.2f}"],
        ["Descuento:", f"C$ {factura['descuento']:,.2f}"],
        ["TOTAL:", f"C$ {factura['total']:,.2f}"],
        ["Recibido:", f"C$ {factura['recibido']:,.2f}"],
        ["Cambio:", f"C$ {factura['cambio']:,.2f}"]
    ]

    tabla_resumen = Table(
        resumen,
        colWidths=[350, 130],
        hAlign="RIGHT"
    )

    tabla_resumen.setStyle(TableStyle([
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, 2), (-1, 2),
         colors.HexColor("#176B55")),
        ("PADDING", (0, 0), (-1, -1), 6),
        ("LINEABOVE", (0, 2), (-1, 2), 1, colors.grey)
    ]))

    elementos.append(tabla_resumen)
    elementos.append(Spacer(1, 25))

    elementos.append(
        Paragraph(
            "¡Gracias por su compra!",
            ParagraphStyle(
                "Gracias",
                parent=estilos["Normal"],
                alignment=TA_CENTER,
                fontSize=12
            )
        )
    )

    documento.build(elementos)

    buffer.seek(0)

    return buffer.getvalue()


# =====================================================
# MOSTRAR FACTURA
# =====================================================

def mostrar_factura(factura):

    st.divider()
    st.subheader("Factura registrada correctamente")

    st.success("La venta se guardó en la base de datos.")

    st.write(f"**Número de factura:** {factura['numero']}")
    st.write(f"**Fecha:** {factura['fecha']}")
    st.write(f"**Cliente:** {factura['cliente']}")
    st.write(f"**Método de pago:** {factura['metodo_pago']}")

    st.dataframe(
        pd.DataFrame(factura["productos"]),
        use_container_width=True,
        hide_index=True
    )

    st.metric(
        "TOTAL DE LA FACTURA",
        f"C$ {factura['total']:,.2f}"
    )

    archivo_pdf = generar_pdf(factura)

    st.download_button(
        label="📄 DESCARGAR FACTURA PDF",
        data=archivo_pdf,
        file_name=f"Factura_{factura['numero']}.pdf",
        mime="application/pdf",
        use_container_width=True
    )


# =====================================================
# CARGAR PRODUCTOS DISPONIBLES
# =====================================================

def cargar_productos():

    consulta = """
        SELECT codigo, nombre, precio, cantidad,
               codigo_barras, vencimiento
        FROM productos
        WHERE cantidad > 0
        ORDER BY nombre ASC
    """

    return consultar_dataframe(consulta)


# =====================================================
# REGISTRAR VENTA EN LA BASE DE DATOS
# =====================================================

def registrar_venta(
    carrito,
    cliente,
    metodo_pago,
    descuento,
    recibido
):

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        factura_id = datetime.now().strftime(
            "F-%Y%m%d-%H%M%S-%f"
        )

        productos_factura = []
        subtotal = Decimal("0.00")

        # Verificar nuevamente el inventario
        # y bloquear las filas durante la operación.

        productos_bloqueados = []

        for item in carrito:

            cursor.execute("""
                SELECT codigo, nombre, precio,
                       cantidad, vencimiento
                FROM productos
                WHERE codigo = %s
                FOR UPDATE
            """, (item["codigo"],))

            actual = cursor.fetchone()

            if not actual:
                raise ValueError(
                    f"El producto {item['nombre']} ya no existe."
                )

            codigo, nombre, precio, stock, vencimiento = actual

            tipo, mensaje = estado_vencimiento(vencimiento)

            if tipo == "danger":
                raise ValueError(
                    f"{nombre} está vencido. No se puede vender."
                )

            if stock < item["cantidad"]:
                raise ValueError(
                    f"Stock insuficiente de {nombre}. "
                    f"Disponible: {stock}."
                )

            precio = dinero(precio)

            cantidad = int(item["cantidad"])

            total_linea = dinero(precio * cantidad)

            subtotal += total_linea

            productos_bloqueados.append({
                "codigo": codigo,
                "nombre": nombre,
                "precio": precio,
                "cantidad": cantidad,
                "total_original": total_linea
            })

        descuento = dinero(descuento)

        if descuento < 0 or descuento > subtotal:
            raise ValueError("El descuento no es válido.")

        total_final = dinero(subtotal - descuento)

        if recibido < total_final:
            raise ValueError(
                "El dinero recibido no cubre el total de la venta."
            )

        # Distribuir el descuento proporcionalmente
        # entre los productos de la factura.

        descuento_restante = descuento

        for indice, item in enumerate(productos_bloqueados):

            if indice == len(productos_bloqueados) - 1:
                descuento_linea = descuento_restante
            elif subtotal > 0:
                descuento_linea = dinero(
                    descuento * item["total_original"] / subtotal
                )
                descuento_restante -= descuento_linea
            else:
                descuento_linea = Decimal("0.00")

            total_linea = dinero(
                item["total_original"] - descuento_linea
            )

            # Guardar cada medicamento como una fila
            # en la tabla ventas.

            cursor.execute("""
                INSERT INTO ventas (
                    fecha,
                    codigo,
                    nombre,
                    cantidad,
                    precio_unitario,
                    total,
                    factura_id
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                fecha,
                item["codigo"],
                item["nombre"],
                item["cantidad"],
                item["precio"],
                total_linea,
                factura_id
            ))

            # Descontar unidades del inventario.

            cursor.execute("""
                UPDATE productos
                SET cantidad = cantidad - %s
                WHERE codigo = %s
            """, (
                item["cantidad"],
                item["codigo"]
            ))

            productos_factura.append({
                "codigo": item["codigo"],
                "nombre": item["nombre"],
                "precio": float(item["precio"]),
                "cantidad": item["cantidad"],
                "total": float(total_linea)
            })

        conexion.commit()

        cambio = dinero(recibido - total_final)

        factura = {
            "numero": factura_id,
            "fecha": fecha,
            "cliente": cliente,
            "metodo_pago": metodo_pago,
            "productos": productos_factura,
            "subtotal": float(subtotal),
            "descuento": float(descuento),
            "total": float(total_final),
            "recibido": float(recibido),
            "cambio": float(cambio)
        }

        return factura

    except Exception:

        conexion.rollback()
        raise

    finally:

        cursor.close()
        conexion.close()


# =====================================================
# MÓDULO PRINCIPAL DE VENTAS
# =====================================================

def mostrar_ventas():

    st.title("🛒 Punto de venta")
    st.write("Farmacia Liebe - Registro de ventas")

    # Inicializar variables de sesión.

    if "carrito" not in st.session_state:
        st.session_state.carrito = []

    if "ultima_factura" not in st.session_state:
        st.session_state.ultima_factura = None

    if "codigo_escaneado" not in st.session_state:
        st.session_state.codigo_escaneado = ""

    # -------------------------------------------------
    # MOSTRAR ÚLTIMA FACTURA
    # -------------------------------------------------

    if st.session_state.ultima_factura:

        mostrar_factura(st.session_state.ultima_factura)

        if st.button(
            "Nueva venta",
            use_container_width=True
        ):
            st.session_state.ultima_factura = None
            st.rerun()

        return

    # -------------------------------------------------
    # CONSULTAR PRODUCTOS
    # -------------------------------------------------

    try:
        productos = cargar_productos()

    except Exception as error:
        st.error(f"No se pudieron cargar los productos: {error}")
        return

    if productos.empty:

        st.warning(
            "No hay medicamentos disponibles para vender."
        )
        return

    # -------------------------------------------------
    # ESCANEAR CÓDIGO DE BARRAS
    # -------------------------------------------------

    st.divider()
    st.subheader("1. Buscar medicamento")

    st.write("Escanea el código de barras o busca el medicamento.")

    codigo_leido = qrcode_scanner(
        key="scanner_ventas"
    )

    if codigo_leido:

        codigo_leido = str(codigo_leido).strip()

        if codigo_leido != st.session_state.codigo_escaneado:

            st.session_state.codigo_escaneado = codigo_leido

            coincidencia = productos[
                (productos["codigo_barras"].fillna("").astype(str)
                 == codigo_leido)
                |
                (productos["codigo"].astype(str) == codigo_leido)
            ]

            if not coincidencia.empty:

                codigo_encontrado = str(
                    coincidencia.iloc[0]["codigo"]
                )

                st.session_state.producto_seleccionado = (
                    codigo_encontrado
                )

                st.success("Medicamento encontrado.")

            else:
                st.warning(
                    "No se encontró un medicamento con ese código."
                )

    codigos = productos["codigo"].astype(str).tolist()

    def mostrar_nombre(codigo):

        fila = productos[
            productos["codigo"].astype(str) == str(codigo)
        ]

        if fila.empty:
            return str(codigo)

        return (
            f"{fila.iloc[0]['nombre']} "
            f"— Código: {codigo}"
        )

    codigo_predeterminado = st.session_state.get(
        "producto_seleccionado"
    )

    if codigo_predeterminado not in codigos:
        codigo_predeterminado = codigos[0]

    indice = codigos.index(codigo_predeterminado)

    codigo_seleccionado = st.selectbox(
        "Selecciona el medicamento",
        codigos,
        index=indice,
        format_func=mostrar_nombre
    )

    producto_seleccionado = productos[
        productos["codigo"].astype(str)
        == str(codigo_seleccionado)
    ].iloc[0]

    nombre = producto_seleccionado["nombre"]
    precio = float(producto_seleccionado["precio"])
    stock = int(producto_seleccionado["cantidad"])
    vencimiento = producto_seleccionado["vencimiento"]

    st.write(f"**Medicamento:** {nombre}")
    st.write(f"**Precio:** C$ {precio:,.2f}")
    st.write(f"**Existencias:** {stock}")

    mostrar_alerta_vencimiento(vencimiento)

    # -------------------------------------------------
    # AGREGAR AL CARRITO
    # -------------------------------------------------

    cantidad_agregar = st.number_input(
        "Cantidad a vender",
        min_value=1,
        max_value=max(stock, 1),
        value=1,
        step=1,
        key="cantidad_agregar"
    )

    if st.button(
        "➕ AGREGAR AL CARRITO",
        use_container_width=True
    ):

        tipo, mensaje = estado_vencimiento(vencimiento)

        if tipo == "danger":

            st.error(
                "No puedes vender un medicamento vencido."
            )

        else:

            cantidad_existente = sum(
                item["cantidad"]
                for item in st.session_state.carrito
                if item["codigo"] == codigo_seleccionado
            )

            if cantidad_existente + cantidad_agregar > stock:

                st.error(
                    "No hay suficientes unidades disponibles."
                )

            else:

                encontrado = False

                for item in st.session_state.carrito:

                    if item["codigo"] == codigo_seleccionado:

                        item["cantidad"] += int(cantidad_agregar)
                        encontrado = True
                        break

                if not encontrado:

                    st.session_state.carrito.append({
                        "codigo": str(codigo_seleccionado),
                        "nombre": str(nombre),
                        "precio": precio,
                        "cantidad": int(cantidad_agregar)
                    })

                st.success("Medicamento agregado al carrito.")
                st.rerun()

    # -------------------------------------------------
    # CARRITO DE COMPRAS
    # -------------------------------------------------

    st.divider()
    st.subheader("2. Carrito de compras")

    if not st.session_state.carrito:

        st.info("Todavía no has agregado medicamentos.")

        return

    subtotal = Decimal("0.00")

    for indice, item in enumerate(
        st.session_state.carrito
    ):

        total_item = dinero(
            item["precio"] * item["cantidad"]
        )

        subtotal += total_item

        with st.container(border=True):

            col_info, col_eliminar = st.columns([5, 1])

            with col_info:

                st.markdown(f"**{item['nombre']}**")

                st.write(
                    f"Código: {item['codigo']}  \n"
                    f"Precio unitario: C$ {item['precio']:,.2f}  \n"
                    f"Cantidad: {item['cantidad']}  \n"
                    f"Total: C$ {total_item:,.2f}"
                )

            with col_eliminar:

                if st.button(
                    "🗑️",
                    key=f"quitar_{indice}",
                    help="Eliminar del carrito"
                ):

                    st.session_state.carrito.pop(indice)
                    st.rerun()

    st.metric(
        "Subtotal",
        f"C$ {float(subtotal):,.2f}"
    )

    if st.button(
        "Vaciar carrito",
        use_container_width=True
    ):

        st.session_state.carrito = []
        st.rerun()

    # -------------------------------------------------
    # DATOS DE LA VENTA
    # -------------------------------------------------

    st.divider()
    st.subheader("3. Datos de pago")

    with st.form("formulario_confirmar_venta"):

        cliente = st.text_input(
            "Nombre del cliente",
            value="Cliente general"
        )

        metodo_pago = st.selectbox(
            "Método de pago",
            ["Efectivo", "Transferencia"]
        )

        descuento = st.number_input(
            "Descuento (C$)",
            min_value=0.0,
            max_value=float(subtotal),
            value=0.0,
            step=1.0
        )

        total_final = max(
            Decimal("0.00"),
            subtotal - dinero(descuento)
        )

        st.write(
            f"**Total a pagar: C$ {float(total_final):,.2f}**"
        )

        if metodo_pago == "Efectivo":

            recibido = st.number_input(
                "Dinero recibido (C$)",
                min_value=0.0,
                value=float(total_final),
                step=1.0
            )

            cambio = max(
                0.0,
                recibido - float(total_final)
            )

            st.write(f"**Cambio: C$ {cambio:,.2f}**")

        else:

            recibido = float(total_final)

            st.info(
                "Verifica que la transferencia haya sido recibida "
                "antes de confirmar la venta."
            )

        confirmar = st.form_submit_button(
            "✅ CONFIRMAR Y REGISTRAR VENTA",
            use_container_width=True
        )

    # -------------------------------------------------
    # GUARDAR VENTA
    # -------------------------------------------------

    if confirmar:

        if not st.session_state.carrito:

            st.error("El carrito está vacío.")

        elif not cliente.strip():

            st.error("Debes ingresar el nombre del cliente.")

        elif recibido < float(total_final):

            st.error(
                "El dinero recibido es menor que el total."
            )

        else:

            try:

                factura = registrar_venta(
                    carrito=st.session_state.carrito.copy(),
                    cliente=cliente.strip(),
                    metodo_pago=metodo_pago,
                    descuento=descuento,
                    recibido=recibido
                )

                st.session_state.ultima_factura = factura
                st.session_state.carrito = []
                st.session_state.codigo_escaneado = ""

                st.rerun()

            except ValueError as error:

                st.error(str(error))

            except Exception as error:

                st.error(
                    "No se pudo registrar la venta. "
                    "La operación fue cancelada y el inventario "
                    f"no se modificó. Detalle: {error}"
                )