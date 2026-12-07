import streamlit as st
import pandas as pd
from database import conectar_db


# ==========================================
# CONSULTAR DATOS EN SUPABASE
# ==========================================

def consultar_datos(consulta):

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute(consulta)

        resultados = cursor.fetchall()

        columnas = [
            descripcion[0]
            for descripcion in cursor.description
        ]

        return pd.DataFrame(
            resultados,
            columns=columnas
        )

    finally:

        cursor.close()
        conexion.close()


# ==========================================
# MÓDULO DE REPORTES
# ==========================================

def mostrar_reportes():

    st.title("📊 Reportes Generales")
    st.write("Resumen de operaciones de Farmacia Liebe")
    st.divider()

    # ======================================
    # REPORTE DE VENTAS ACTIVAS
    # ======================================

    try:

        # FACTURAS ACTIVAS: NO INCLUYE ANULADAS

        facturas = consultar_datos("""
            SELECT
                factura_id,
                fecha,
                cliente,
                metodo_pago,
                subtotal,
                descuento,
                total,
                estado
            FROM facturas
            WHERE UPPER(COALESCE(estado, 'ACTIVA')) <> 'ANULADA'
            ORDER BY fecha DESC
        """)

        # DETALLES DE VENTAS ACTIVAS

        ventas = consultar_datos("""
            SELECT
                v.id,
                v.fecha,
                v.codigo,
                v.nombre,
                v.cantidad,
                v.precio_unitario,
                v.total,
                v.factura_id
            FROM ventas v
            INNER JOIN facturas f
                ON f.factura_id = v.factura_id
            WHERE UPPER(COALESCE(f.estado, 'ACTIVA')) <> 'ANULADA'
            ORDER BY v.id DESC
        """)

        st.subheader("Resumen de ventas")

        # ==================================
        # CALCULAR INDICADORES
        # ==================================

        total_ventas = len(facturas)

        ingresos = (
            pd.to_numeric(
                facturas["total"],
                errors="coerce"
            ).fillna(0).sum()
            if not facturas.empty else 0
        )

        unidades = (
            pd.to_numeric(
                ventas["cantidad"],
                errors="coerce"
            ).fillna(0).sum()
            if not ventas.empty else 0
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Ventas realizadas",
            int(total_ventas)
        )

        col2.metric(
            "Ingresos",
            f"C$ {ingresos:,.2f}"
        )

        col3.metric(
            "Unidades vendidas",
            int(unidades)
        )

        st.success(
            "Los indicadores excluyen las facturas anuladas."
        )

        # ==================================
        # VENTAS POR DÍA
        # ==================================

        st.subheader("📅 Ventas por día")

        if not facturas.empty:

            facturas["fecha"] = pd.to_datetime(
                facturas["fecha"],
                errors="coerce"
            )

            facturas["total"] = pd.to_numeric(
                facturas["total"],
                errors="coerce"
            ).fillna(0)

            facturas_validas = facturas.dropna(
                subset=["fecha"]
            )

            if not facturas_validas.empty:

                diario = (
                    facturas_validas
                    .assign(
                        dia=facturas_validas["fecha"].dt.date
                    )
                    .groupby("dia")["total"]
                    .sum()
                )

                st.bar_chart(diario)

                # ==================================
                # VENTAS POR MES
                # ==================================

                st.subheader("📈 Ventas por mes")

                mensual = (
                    facturas_validas
                    .assign(
                        mes=facturas_validas["fecha"]
                        .dt.to_period("M")
                        .astype(str)
                    )
                    .groupby("mes")["total"]
                    .sum()
                )

                st.bar_chart(mensual)

            else:

                st.info("No hay fechas válidas para mostrar.")

        else:

            st.info("Todavía no hay ventas activas.")

        # ==================================
        # HISTORIAL DE VENTAS ACTIVAS
        # ==================================

        st.subheader("🛒 Detalle de ventas válidas")

        if not ventas.empty:

            ventas["fecha"] = pd.to_datetime(
                ventas["fecha"],
                errors="coerce"
            )

            st.dataframe(
                ventas,
                use_container_width=True,
                hide_index=True
            )

            csv = ventas.to_csv(
                index=False
            ).encode("utf-8-sig")

            st.download_button(
                "Descargar reporte de ventas activas",
                data=csv,
                file_name="reporte_ventas_activas.csv",
                mime="text/csv"
            )

        else:

            st.info("No existen detalles de ventas activas.")

        # ==================================
        # HISTORIAL DE FACTURAS ANULADAS
        # ==================================

        st.divider()

        st.subheader("📑 Historial de facturas anuladas")

        anuladas = consultar_datos("""
            SELECT
                factura_id AS "Factura",
                fecha AS "Fecha de venta",
                cliente AS "Cliente",
                total AS "Total original",
                fecha_anulacion AS "Fecha de anulación",
                motivo_anulacion AS "Motivo",
                anulada_por AS "Anulada por",
                estado AS "Estado"
            FROM facturas
            WHERE UPPER(COALESCE(estado, 'ACTIVA')) = 'ANULADA'
            ORDER BY fecha_anulacion DESC NULLS LAST
        """)

        if not anuladas.empty:

            st.warning(
                f"Hay {len(anuladas)} factura(s) anulada(s). "
                "Estas no se incluyen en los ingresos."
            )

            st.dataframe(
                anuladas,
                use_container_width=True,
                hide_index=True
            )

            csv_anuladas = anuladas.to_csv(
                index=False
            ).encode("utf-8-sig")

            st.download_button(
                "Descargar historial de anulaciones",
                data=csv_anuladas,
                file_name="historial_anulaciones.csv",
                mime="text/csv"
            )

        else:

            st.info("No hay facturas anuladas registradas.")

    except Exception as error:

        st.error(
            f"Error en el reporte de ventas: {error}"
        )

    st.divider()

    # ======================================
    # REPORTE DE INVENTARIO
    # ======================================

    st.subheader("📦 Estado del inventario")

    try:

        productos = consultar_datos("""
            SELECT *
            FROM productos
        """)

        if not productos.empty:

            productos["cantidad"] = pd.to_numeric(
                productos["cantidad"],
                errors="coerce"
            ).fillna(0)

            col1, col2 = st.columns(2)

            col1.metric(
                "Productos registrados",
                len(productos)
            )

            col2.metric(
                "Unidades disponibles",
                int(productos["cantidad"].sum())
            )

            # ==================================
            # EXISTENCIAS BAJAS
            # ==================================

            st.subheader(
                "Medicamentos con pocas existencias"
            )

            bajos = productos[
                productos["cantidad"] <= 5
            ]

            if not bajos.empty:

                st.warning(
                    "Hay medicamentos con existencias bajas."
                )

                st.dataframe(
                    bajos,
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.success(
                    "No hay productos con existencias bajas."
                )

            # ==================================
            # PRÓXIMOS VENCIMIENTOS
            # ==================================

            st.subheader(
                "Medicamentos próximos a vencer"
            )

            vencimientos = productos.copy()

            vencimientos["vencimiento"] = pd.to_datetime(
                vencimientos["vencimiento"],
                errors="coerce"
            )

            fecha_actual = pd.Timestamp.today().normalize()

            proximos = vencimientos[
                (
                    vencimientos["vencimiento"] >= fecha_actual
                ) &
                (
                    vencimientos["vencimiento"] <=
                    fecha_actual + pd.Timedelta(days=90)
                )
            ]

            if not proximos.empty:

                st.warning(
                    "Medicamentos que vencen en los próximos 90 días."
                )

                st.dataframe(
                    proximos,
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.success(
                    "No hay vencimientos próximos registrados."
                )

            # ==================================
            # INVENTARIO COMPLETO
            # ==================================

            st.subheader("Inventario completo")

            st.dataframe(
                productos,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "No hay productos registrados."
            )

    except Exception as error:

        st.error(
            f"Error en el reporte de inventario: {error}"
        )