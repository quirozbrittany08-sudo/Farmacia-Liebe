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

        productos_bloqueados = []

        # ==========================================
        # 1. VERIFICAR Y BLOQUEAR INVENTARIO
        # ==========================================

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

            cantidad = int(item["cantidad"])

            if cantidad <= 0:
                raise ValueError(
                    f"La cantidad de {nombre} no es válida."
                )

            if stock < cantidad:
                raise ValueError(
                    f"Stock insuficiente de {nombre}. "
                    f"Disponible: {stock}."
                )

            precio = dinero(precio)

            total_linea = dinero(precio * cantidad)

            subtotal += total_linea

            productos_bloqueados.append({
                "codigo": codigo,
                "nombre": nombre,
                "precio": precio,
                "cantidad": cantidad,
                "total_original": total_linea
            })

        # ==========================================
        # 2. CALCULAR TOTALES
        # ==========================================

        descuento = dinero(descuento)
        recibido = dinero(recibido)

        if descuento < 0 or descuento > subtotal:
            raise ValueError(
                "El descuento no es válido."
            )

        total_final = dinero(subtotal - descuento)

        if recibido < total_final:
            raise ValueError(
                "El dinero recibido no cubre el total de la venta."
            )

        cambio = dinero(recibido - total_final)

        # ==========================================
        # 3. REGISTRAR PRIMERO LA FACTURA
        # ==========================================

        cursor.execute("""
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
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            factura_id,
            fecha,
            cliente,
            metodo_pago,
            subtotal,
            descuento,
            total_final,
            recibido,
            cambio
        ))

        # ==========================================
        # 4. REGISTRAR PRODUCTOS Y DESCONTAR STOCK
        # ==========================================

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

            # Registrar detalle de venta.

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
                  AND cantidad >= %s
            """, (
                item["cantidad"],
                item["codigo"],
                item["cantidad"]
            ))

            if cursor.rowcount != 1:
                raise ValueError(
                    f"No se pudo actualizar el inventario "
                    f"de {item['nombre']}."
                )

            productos_factura.append({
                "codigo": item["codigo"],
                "nombre": item["nombre"],
                "precio": float(item["precio"]),
                "cantidad": item["cantidad"],
                "total": float(total_linea)
            })

        # ==========================================
        # 5. CONFIRMAR TODA LA OPERACIÓN
        # ==========================================

        conexion.commit()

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