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

    st.title("Reportes Generales")
    st.write("Resumen de operaciones de Farmacia Liebe")
    st.divider()

    # ======================================
    # REPORTE DE VENTAS
    # ======================================

    try:

        ventas = consultar_datos("""
            SELECT *
            FROM ventas
            ORDER BY id DESC
        """)

        st.subheader("Resumen de ventas")

        if not ventas.empty:

            ventas["fecha"] = pd.to_datetime(
                ventas["fecha"],
                errors="coerce"
            )

            ventas["total"] = pd.to_numeric(
                ventas["total"],
                errors="coerce"
            ).fillna(0)

            ventas["cantidad"] = pd.to_numeric(
                ventas["cantidad"],
                errors="coerce"
            ).fillna(0)

            total_ventas = len(ventas)
            ingresos = ventas["total"].sum()
            unidades = ventas["cantidad"].sum()

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Ventas realizadas",
                total_ventas
            )

            col2.metric(
                "Ingresos",
                f"C$ {ingresos:,.2f}"
            )

            col3.metric(
                "Unidades vendidas",
                int(unidades)
            )

            # ==================================
            # VENTAS POR DÍA
            # ==================================

            st.subheader("Ventas por día")

            ventas_validas = ventas.dropna(
                subset=["fecha"]
            )

            if not ventas_validas.empty:

                diario = (
                    ventas_validas
                    .assign(
                        dia=ventas_validas["fecha"].dt.date
                    )
                    .groupby("dia")["total"]
                    .sum()
                )

                st.bar_chart(diario)

                # ==================================
                # VENTAS POR MES
                # ==================================

                st.subheader("Ventas por mes")

                mensual = (
                    ventas_validas
                    .assign(
                        mes=ventas_validas["fecha"]
                        .dt.to_period("M")
                        .astype(str)
                    )
                    .groupby("mes")["total"]
                    .sum()
                )

                st.bar_chart(mensual)

            # ==================================
            # HISTORIAL DE VENTAS
            # ==================================

            st.subheader("Historial de ventas")

            st.dataframe(
                ventas,
                use_container_width=True,
                hide_index=True
            )

            csv = ventas.to_csv(
                index=False
            ).encode("utf-8-sig")

            st.download_button(
                "Descargar reporte de ventas",
                data=csv,
                file_name="reporte_ventas.csv",
                mime="text/csv"
            )

        else:

            st.info(
                "Todavía no existen ventas registradas."
            )

    except Exception as error:

        st.error(
            f"Error en el reporte de ventas: {error}"
        )

    st.divider()

    # ======================================
    # REPORTE DE INVENTARIO
    # ======================================

    st.subheader("Estado del inventario")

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