import streamlit as st
import pandas as pd
from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO

from database import conectar_db

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)


# =====================================================
# FUNCIONES GENERALES
# =====================================================

def dinero(valor):
    try:
        return Decimal(str(valor)).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )
    except Exception:
        return Decimal("0.00")


def convertir_fecha(fecha):
    if not fecha:
        return None

    try:
        return datetime.strptime(
            str(fecha)[:10],
            "%Y-%m-%d"
        ).date()
    except Exception:
        return None


def estado_vencimiento(fecha):
    fecha_vencimiento = convertir_fecha(fecha)

    if fecha_vencimiento is None:
        return "normal", "Sin fecha de vencimiento registrada."

    hoy = date.today()

    if fecha_vencimiento < hoy:
        return "danger", "Producto vencido."

    if fecha_vencimiento == hoy:
        return "warning", "Vence hoy."

    dias = (fecha_vencimiento - hoy).days

    if dias <= 30:
        return "warning", f"Vence dentro de {dias} días."

    return "normal", "Producto vigente."


# =====================================================
# CONSULTAR PRODUCTOS
# =====================================================

def cargar_productos():
    conexion = conectar_db()

    try:
        consulta = """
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
            WHERE cantidad > 0
            ORDER BY nombre
        """

        return pd.read_sql_query(consulta, conexion)

    finally:
        conexion.close()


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
        "TituloFactura",
        parent=estilos["Title"],
        alignment=TA_CENTER,
        fontSize=18,
        textColor=colors.HexColor("#174A70"),
        spaceAfter=15
    )

    elementos = []

    elementos.append(
        Paragraph("FARMACIA LIEBE", titulo)
    )

    elementos.append(
        Paragraph(
            "COMPROBANTE DE VENTA",
            estilos["Heading2"]
        )
    )

    elementos.append(Spacer(1, 10))

    elementos.append(
        Paragraph(
            f"<b>Factura:</b> {factura['numero']}",
            estilos["Normal"]
        )
    )

    elementos.append(
        Paragraph(
            f"<b>Fecha:</b> {factura['fecha']}",
            estilos["Normal"]
        )
    )

    elementos.append(
        Paragraph(
            f"<b>Cliente:</b> {factura['cliente']}",
            estilos["Normal"]
        )
    )

    elementos.append(
        Paragraph(
            f"<b>Método de pago:</b> {factura['metodo_pago']}",
            estilos["Normal"]
        )
    )

    elementos.append(Spacer(1, 15))

    datos = [
        ["Código", "Producto", "Cantidad", "Precio", "Total"]
    ]

    for producto in factura["productos"]:
        datos.append([
            str(producto["codigo"]),
            str(producto["nombre"]),
            str(producto["cantidad"]),
            f"C$ {producto['precio']:.2f}",
            f"C$ {producto['total']:.2f}"
        ])

    tabla = Table(
        datos,
        colWidths=[65, 205, 55, 75, 75]
    )

    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#174A70")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (2, 1), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8)
    ]))

    elementos.append(tabla)
    elementos.append(Spacer(1, 20))

    resumen = [
        ["Subtotal:", f"C$ {factura['subtotal']:.2f}"],
        ["Descuento:", f"C$ {factura['descuento']:.2f}"],
        ["TOTAL:", f"C$ {factura['total']:.2f}"],
        ["Recibido:", f"C$ {factura['recibido']:.2f}"],
        ["Cambio:", f"C$ {factura['cambio']:.2f}"]
    ]

    tabla_resumen = Table(
        resumen,
        colWidths=[350, 125],
        hAlign="RIGHT"
    )

    tabla_resumen.setStyle(TableStyle([
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
        ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#DCEAF3")),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 7)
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

    return buffer


# =====================================================
# MOSTRAR FACTURA
# =====================================================

def mostrar_factura(factura):

    st.success("¡Venta registrada correctamente!")

    st.subheader("Factura de venta")

    st.write(f"**Número:** {factura['numero']}")
    st.write(f"**Fecha:** {factura['fecha']}")
    st.write(f"**Cliente:** {factura['cliente']}")
    st.write(f"**Método de pago:** {factura['metodo_pago']}")

    tabla = pd.DataFrame(factura["productos"])

    st.dataframe(
        tabla,
        use_container_width=True,
        hide_index=True
    )

    col1, col2 = st.columns(2)

    with col1:
        st.write(f"**Subtotal:** C$ {factura['subtotal']:.2f}")
        st.write(f"**Descuento:** C$ {factura['descuento']:.2f}")
        st.write(f"**Total:** C$ {factura['total']:.2f}")

    with col2:
        st.write(f"**Recibido:** C$ {factura['recibido']:.2f}")
        st.write(f"**Cambio:** C$ {factura['cambio']:.2f}")

    pdf = generar_pdf(factura)

    st.download_button(
        label="Descargar factura PDF",
        data=pdf,
        file_name=f"Factura_{factura['numero']}.pdf",
        mime="application/pdf",
        use_container_width=True
    )


# =====================================================
# REGISTRAR VENTA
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

        fecha = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        factura_id = datetime.now().strftime(
            "F-%Y%m%d-%H%M%S-%f"
        )

        productos_factura = []
        productos_bloqueados = []

        subtotal = Decimal("0.00")

        # BLOQUEAR Y VERIFICAR PRODUCTOS

        for item in carrito:

            cursor.execute("""
                SELECT
                    codigo,
                    nombre,
                    precio,
                    cantidad,
                    vencimiento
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
                    f"Existencias insuficientes de {nombre}. "
                    f"Disponible: {stock}."
                )

            precio = dinero(precio)

            total_linea = dinero(
                precio * cantidad
            )

            subtotal += total_linea

            productos_bloqueados.append({
                "codigo": codigo,
                "nombre": nombre,
                "precio": precio,
                "cantidad": cantidad,
                "total_original": total_linea
            })

        if not productos_bloqueados:
            raise ValueError("El carrito está vacío.")

        # CALCULAR TOTALES

        descuento = dinero(descuento)
        recibido = dinero(recibido)

        if descuento < 0 or descuento > subtotal:
            raise ValueError("El descuento no es válido.")

        total_final = dinero(
            subtotal - descuento
        )

        if recibido < total_final:
            raise ValueError(
                "El dinero recibido no cubre el total."
            )

        cambio = dinero(
            recibido - total_final
        )

        # INSERTAR FACTURA PADRE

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

        # INSERTAR DETALLES Y DESCONTAR INVENTARIO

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


# =====================================================
# ANULAR VENTA Y DEVOLVER INVENTARIO
# =====================================================

def anular_venta(factura_id, motivo):

    if st.session_state.get("rol") != "Administrador":
        raise PermissionError(
            "No tienes permiso para anular ventas."
        )

    motivo = motivo.strip()

    if not motivo:
        raise ValueError(
            "Debes escribir el motivo de la anulación."
        )

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            SELECT factura_id, estado
            FROM facturas
            WHERE factura_id = %s
            FOR UPDATE
        """, (factura_id,))

        factura = cursor.fetchone()

        if not factura:
            raise ValueError("La factura no existe.")

        if (factura[1] or "ACTIVA") != "ACTIVA":
            raise ValueError(
                "Esta factura ya fue anulada anteriormente."
            )

        cursor.execute("""
            SELECT codigo, SUM(cantidad)
            FROM ventas
            WHERE factura_id = %s
            GROUP BY codigo
            ORDER BY codigo
        """, (factura_id,))

        productos = cursor.fetchall()

        if not productos:
            raise ValueError(
                "La factura no tiene productos registrados."
            )

        # Verificar todos los productos antes de modificar stock.

        for codigo, cantidad in productos:

            cursor.execute("""
                SELECT codigo
                FROM productos
                WHERE codigo = %s
                FOR UPDATE
            """, (codigo,))

            if not cursor.fetchone():
                raise ValueError(
                    f"No se encontró el producto {codigo}. "
                    "No se modificó el inventario."
                )

        # Devolver las cantidades.

        for codigo, cantidad in productos:

            cursor.execute("""
                UPDATE productos
                SET cantidad = cantidad + %s
                WHERE codigo = %s
            """, (int(cantidad), codigo))

            if cursor.rowcount != 1:
                raise ValueError(
                    f"No se pudo devolver el producto {codigo}."
                )

        usuario = st.session_state.get(
            "nombre_usuario",
            "Administrador"
        )

        cursor.execute("""
            UPDATE facturas
            SET
                estado = 'ANULADA',
                fecha_anulacion = CURRENT_TIMESTAMP,
                motivo_anulacion = %s,
                anulada_por = %s
            WHERE factura_id = %s
              AND estado = 'ACTIVA'
        """, (
            motivo,
            usuario,
            factura_id
        ))

        if cursor.rowcount != 1:
            raise ValueError(
                "No se pudo actualizar el estado de la factura."
            )

        conexion.commit()

        return True

    except Exception:
        conexion.rollback()
        raise

    finally:
        cursor.close()
        conexion.close()


# =====================================================
# HISTORIAL DE FACTURAS Y ANULACIONES
# =====================================================

def mostrar_historial_anulacion():

    st.divider()

    st.header("📋 Historial y anulación de ventas")

    if st.session_state.get("rol") != "Administrador":
        st.error("No tienes autorización para acceder.")
        return

    conexion = conectar_db()

    try:

        busqueda = st.text_input(
            "Buscar factura por número",
            placeholder="Escribe el número de factura",
            key="buscar_factura_historial"
        ).strip()

        cursor = conexion.cursor()

        if busqueda:
            cursor.execute("""
                SELECT
                    factura_id,
                    fecha,
                    cliente,
                    metodo_pago,
                    total,
                    estado
                FROM facturas
                WHERE factura_id ILIKE %s
                ORDER BY fecha DESC
                LIMIT 50
            """, (f"%{busqueda}%",))
        else:
            cursor.execute("""
                SELECT
                    factura_id,
                    fecha,
                    cliente,
                    metodo_pago,
                    total,
                    estado
                FROM facturas
                ORDER BY fecha DESC
                LIMIT 50
            """)

        registros = cursor.fetchall()

        historial = pd.DataFrame(
            registros,
            columns=[
                "Factura",
                "Fecha",
                "Cliente",
                "Método de pago",
                "Total",
                "Estado"
            ]
        )

        cursor.close()

    except Exception as error:
        st.error("No se pudo cargar el historial.")
        st.error(str(error))
        return

    finally:
        conexion.close()

    if historial.empty:
        st.info("No se encontraron facturas.")
        return

    st.subheader("Facturas registradas")

    st.dataframe(
        historial,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Consultar factura")

    factura_seleccionada = st.selectbox(
        "Seleccionar factura",
        options=historial["Factura"].astype(str).tolist(),
        key="factura_para_anular"
    )

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            SELECT
                factura_id,
                fecha,
                cliente,
                metodo_pago,
                subtotal,
                descuento,
                total,
                estado,
                motivo_anulacion,
                fecha_anulacion,
                anulada_por
            FROM facturas
            WHERE factura_id = %s
        """, (factura_seleccionada,))

        factura = cursor.fetchone()

        cursor.execute("""
            SELECT
                codigo,
                nombre,
                cantidad,
                precio_unitario,
                total
            FROM ventas
            WHERE factura_id = %s
            ORDER BY id
        """, (factura_seleccionada,))

        detalles = cursor.fetchall()

    except Exception as error:
        st.error("No se pudo consultar la factura.")
        st.error(str(error))
        return

    finally:
        cursor.close()
        conexion.close()

    if not factura:
        st.warning("Factura no encontrada.")
        return

    st.write(f"**Factura:** {factura[0]}")
    st.write(f"**Fecha:** {factura[1]}")
    st.write(f"**Cliente:** {factura[2]}")
    st.write(f"**Método de pago:** {factura[3]}")

    detalle_df = pd.DataFrame(
        detalles,
        columns=[
            "Código",
            "Producto",
            "Cantidad",
            "Precio unitario",
            "Total"
        ]
    )

    st.write("**Productos vendidos:**")

    st.dataframe(
        detalle_df,
        use_container_width=True,
        hide_index=True
    )

    st.write(f"**Subtotal:** C$ {float(factura[4]):.2f}")
    st.write(f"**Descuento:** C$ {float(factura[5]):.2f}")
    st.write(f"**Total:** C$ {float(factura[6]):.2f}")

    if factura[7] == "ANULADA":

        st.error("Esta factura está ANULADA.")

        st.write(
            f"**Motivo:** {factura[8] or 'No registrado'}"
        )

        st.write(
            f"**Fecha de anulación:** {factura[9] or 'No registrada'}"
        )

        st.write(
            f"**Anulada por:** {factura[10] or 'No registrado'}"
        )

        return

    st.success("Esta factura está ACTIVA.")

    st.warning(
        "Al anular esta factura, los productos vendidos "
        "serán devueltos al inventario."
    )

    motivo = st.text_area(
        "Motivo de anulación",
        placeholder="Escribe el motivo de la anulación",
        key="motivo_anulacion_venta"
    )

    confirmar = st.checkbox(
        "Confirmo que deseo anular esta factura.",
        key="confirmar_anulacion_venta"
    )

    if st.button(
        "🔴 ANULAR VENTA Y DEVOLVER INVENTARIO",
        use_container_width=True,
        type="primary"
    ):

        if not motivo.strip():
            st.error("Debes escribir el motivo.")
        elif not confirmar:
            st.error("Debes confirmar la anulación.")
        else:
            try:

                with st.spinner("Procesando anulación..."):
                    anular_venta(
                        factura_seleccionada,
                        motivo
                    )

                st.success(
                    "Factura anulada y productos devueltos "
                    "correctamente al inventario."
                )

                st.rerun()

            except Exception as error:
                st.error(
                    "No se pudo completar la anulación. "
                    "Los cambios fueron revertidos."
                )
                st.error(str(error))


# =====================================================
# MÓDULO PRINCIPAL DE VENTAS
# =====================================================

def mostrar_ventas():

    st.title("🛒 Punto de venta")

    if "carrito_ventas" not in st.session_state:
        st.session_state.carrito_ventas = []

    if "ultima_factura" not in st.session_state:
        st.session_state.ultima_factura = None

    try:
        productos = cargar_productos()

    except Exception as error:
        st.error("No se pudieron cargar los productos.")
        st.exception(error)
        return

    if productos.empty:
        st.warning("No hay productos disponibles para vender.")

    else:

        # =============================================
        # AGREGAR PRODUCTOS
        # =============================================

        st.subheader("Agregar productos")

        busqueda = st.text_input(
            "Buscar medicamento por nombre o código",
            placeholder="Escribe el nombre o código del medicamento",
            key="busqueda_ventas"
        ).strip()

        disponibles = productos.copy()

        if busqueda:

            mascara = (
                disponibles["nombre"].fillna("").astype(str).str.contains(
                    busqueda,
                    case=False,
                    regex=False
                )
                |
                disponibles["codigo"].fillna("").astype(str).str.contains(
                    busqueda,
                    case=False,
                    regex=False
                )
                |
                disponibles["codigo_barras"].fillna("").astype(str).str.contains(
                    busqueda,
                    case=False,
                    regex=False
                )
            )

            disponibles = disponibles[mascara]

        if disponibles.empty:

            st.warning(
                "No se encontraron productos con esa búsqueda."
            )

        else:

            opciones = {}

            for _, producto in disponibles.iterrows():

                etiqueta = (
                    f"{producto['nombre']} | "
                    f"Código: {producto['codigo']} | "
                    f"Stock: {producto['cantidad']} | "
                    f"C$ {float(producto['precio']):.2f}"
                )

                opciones[etiqueta] = producto["codigo"]

            seleccion = st.selectbox(
                "Seleccionar medicamento",
                options=list(opciones.keys()),
                key="producto_seleccionado_ventas"
            )

            codigo_seleccionado = opciones[seleccion]

            producto_seleccionado = disponibles[
                disponibles["codigo"] == codigo_seleccionado
            ].iloc[0]

            tipo, mensaje = estado_vencimiento(
                producto_seleccionado["vencimiento"]
            )

            if tipo == "danger":
                st.error(mensaje)
            elif tipo == "warning":
                st.warning(mensaje)

            cantidad = st.number_input(
                "Cantidad",
                min_value=1,
                max_value=int(producto_seleccionado["cantidad"]),
                value=1,
                step=1,
                key="cantidad_producto_ventas"
            )

            if st.button(
                "Agregar al carrito",
                use_container_width=True
            ):

                if tipo == "danger":

                    st.error(
                        "No se pueden vender productos vencidos."
                    )

                else:

                    carrito = st.session_state.carrito_ventas

                    encontrado = False

                    for item in carrito:

                        if item["codigo"] == codigo_seleccionado:

                            nueva_cantidad = (
                                item["cantidad"] + int(cantidad)
                            )

                            if nueva_cantidad > int(
                                producto_seleccionado["cantidad"]
                            ):

                                st.error(
                                    "La cantidad supera las existencias disponibles."
                                )

                                encontrado = True
                                break

                            item["cantidad"] = nueva_cantidad
                            encontrado = True
                            break

                    if not encontrado:

                        carrito.append({
                            "codigo": codigo_seleccionado,
                            "nombre": producto_seleccionado["nombre"],
                            "precio": float(producto_seleccionado["precio"]),
                            "cantidad": int(cantidad)
                        })

                    st.session_state.carrito_ventas = carrito

                    st.success("Producto agregado al carrito.")

                    st.rerun()

        # =============================================
        # CARRITO
        # =============================================

        st.divider()

        st.subheader("🧺 Carrito de compra")

        carrito = st.session_state.carrito_ventas

        if not carrito:

            st.info("Todavía no has agregado productos.")

        else:

            subtotal = Decimal("0.00")

            for indice, item in enumerate(carrito):

                total_linea = dinero(
                    Decimal(str(item["precio"])) * item["cantidad"]
                )

                subtotal += total_linea

                col1, col2, col3, col4 = st.columns([4, 2, 2, 1])

                with col1:
                    st.write(f"**{item['nombre']}**")

                with col2:
                    st.write(f"Cantidad: {item['cantidad']}")

                with col3:
                    st.write(f"C$ {total_linea:.2f}")

                with col4:

                    if st.button(
                        "❌",
                        key=f"eliminar_producto_{indice}"
                    ):

                        carrito.pop(indice)

                        st.session_state.carrito_ventas = carrito

                        st.rerun()

            st.write(f"**Subtotal: C$ {subtotal:.2f}**")

            if st.button("Vaciar carrito"):
                st.session_state.carrito_ventas = []
                st.rerun()

            # =========================================
            # DATOS DE LA VENTA
            # =========================================

            st.divider()

            st.subheader("Datos de la venta")

            cliente = st.text_input(
                "Nombre del cliente",
                value="Cliente general",
                key="cliente_ventas"
            )

            metodo_pago = st.selectbox(
                "Método de pago",
                [
                    "Efectivo",
                    "Transferencia",
                    "Tarjeta",
                    "Otro"
                ],
                key="metodo_pago_ventas"
            )

            descuento_valor = st.number_input(
                "Descuento en córdobas (C$)",
                min_value=0.0,
                max_value=float(subtotal),
                value=0.0,
                step=1.0,
                key="descuento_ventas"
            )

            total_final = dinero(
                subtotal - dinero(descuento_valor)
            )

            st.subheader(
                f"TOTAL A PAGAR: C$ {total_final:.2f}"
            )

            recibido = st.number_input(
                "Dinero recibido (C$)",
                min_value=0.0,
                value=float(total_final),
                step=1.0,
                key="recibido_ventas"
            )

            cambio = dinero(
                Decimal(str(recibido)) - total_final
            )

            if cambio >= 0:
                st.success(f"Cambio: C$ {cambio:.2f}")
            else:
                st.warning(f"Falta: C$ {abs(cambio):.2f}")

            # =========================================
            # CONFIRMAR VENTA
            # =========================================

            st.divider()

            if st.button(
                "✅ CONFIRMAR VENTA",
                use_container_width=True,
                type="primary"
            ):

                if not cliente.strip():

                    st.error(
                        "Debes ingresar el nombre del cliente."
                    )

                elif Decimal(str(recibido)) < total_final:

                    st.error(
                        "El dinero recibido es menor que el total."
                    )

                else:

                    try:

                        with st.spinner("Registrando venta..."):

                            factura = registrar_venta(
                                carrito=carrito,
                                cliente=cliente.strip(),
                                metodo_pago=metodo_pago,
                                descuento=descuento_valor,
                                recibido=recibido
                            )

                        st.session_state.ultima_factura = factura
                        st.session_state.carrito_ventas = []

                        st.session_state.descuento_ventas = 0.0
                        st.session_state.recibido_ventas = 0.0

                        st.rerun()

                    except Exception as error:

                        st.error(
                            "No se pudo registrar la venta. "
                            "La operación fue cancelada y el inventario "
                            "no se modificó."
                        )

                        st.error(f"Detalle: {error}")

    # =============================================
    # MOSTRAR ÚLTIMA FACTURA
    # =============================================

    if st.session_state.ultima_factura:

        st.divider()

        mostrar_factura(
            st.session_state.ultima_factura
        )

    # =============================================
    # HISTORIAL SOLO PARA ADMINISTRADOR
    # =============================================

    if st.session_state.get("rol") == "Administrador":

        mostrar_historial_anulacion()