import streamlit as st
import sqlite3
import pandas as pd
from datetime import date


# ==========================================
# CONEXIÓN A LA BASE DE DATOS
# ==========================================

def conectar_db():
    return sqlite3.connect("farmacia.db")


# ==========================================
# CLASIFICAR FECHAS DE VENCIMIENTO
# ==========================================

def clasificar_vencimiento(fecha_vencimiento):

    try:

        if pd.isna(fecha_vencimiento) or not str(fecha_vencimiento).strip():
            return "SIN FECHA", None

        fecha = date.fromisoformat(str(fecha_vencimiento))
        dias = (fecha - date.today()).days

        if dias < 0:
            return "VENCIDO", dias

        elif dias <= 30:
            return "PRÓXIMO A VENCER", dias

        else:
            return "VIGENTE", dias

    except (ValueError, TypeError):
        return "FECHA NO VÁLIDA", None


# ==========================================
# MÓDULO PRINCIPAL DE INVENTARIO
# ==========================================

def mostrar_inventario():

    st.title("📦 Control de Inventario")
    st.subheader("Existencias y vencimiento de medicamentos")

    conexion = conectar_db()

    try:

        productos = pd.read_sql_query(
            "SELECT * FROM productos",
            conexion
        )

        if not productos.empty:

            # ==================================
            # PREPARAR INFORMACIÓN
            # ==================================

            if "vencimiento" not in productos.columns:

                productos["vencimiento"] = None

            if "cantidad" not in productos.columns:

                st.error("No se encontró la columna de existencias.")
                return

            productos["cantidad"] = pd.to_numeric(
                productos["cantidad"],
                errors="coerce"
            ).fillna(0)

            clasificacion = productos["vencimiento"].apply(
                clasificar_vencimiento
            )

            productos["Estado de vencimiento"] = clasificacion.apply(
                lambda resultado: resultado[0]
            )

            productos["Días para vencer"] = clasificacion.apply(
                lambda resultado: resultado[1]
            )

            # Ordenar por vencimiento
            productos_ordenados = productos.copy()

            productos_ordenados["_orden"] = (
                productos_ordenados["Días para vencer"]
                .fillna(999999)
            )

            productos_ordenados = (
                productos_ordenados
                .sort_values(
                    by="_orden",
                    ascending=True
                )
                .drop(columns=["_orden"])
            )

            # ==================================
            # RESUMEN GENERAL
            # ==================================

            st.divider()
            st.header("1. Resumen del inventario")

            total_medicamentos = len(productos)

            vencidos = productos[
                productos["Estado de vencimiento"] == "VENCIDO"
            ]

            proximos = productos[
                productos["Estado de vencimiento"] == "PRÓXIMO A VENCER"
            ]

            vigentes = productos[
                productos["Estado de vencimiento"] == "VIGENTE"
            ]

            sin_fecha = productos[
                productos["Estado de vencimiento"].isin(
                    ["SIN FECHA", "FECHA NO VÁLIDA"]
                )
            ]

            col1, col2 = st.columns(2)

            with col1:

                st.metric(
                    "Total de medicamentos",
                    total_medicamentos
                )

            with col2:

                st.metric(
                    "Medicamentos vigentes",
                    len(vigentes)
                )

            col3, col4 = st.columns(2)

            with col3:

                st.metric(
                    "🔴 Medicamentos vencidos",
                    len(vencidos)
                )

            with col4:

                st.metric(
                    "🟠 Próximos a vencer",
                    len(proximos)
                )

            st.metric(
                "⚪ Sin fecha o fecha inválida",
                len(sin_fecha)
            )

            # ==================================
            # ALERTAS DE VENCIMIENTO
            # ==================================

            st.divider()
            st.header("2. Alertas de vencimiento")

            if not vencidos.empty:

                st.error(
                    f"🔴 ATENCIÓN: Hay {len(vencidos)} "
                    "medicamento(s) vencido(s). "
                    "No deben venderse."
                )

                columnas_alerta = [
                    columna for columna in [
                        "codigo",
                        "nombre",
                        "cantidad",
                        "vencimiento",
                        "Estado de vencimiento",
                        "Días para vencer"
                    ]
                    if columna in vencidos.columns
                ]

                st.dataframe(
                    vencidos[columnas_alerta],
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.success("No hay medicamentos vencidos.")

            if not proximos.empty:

                st.warning(
                    f"🟠 PRIORIDAD DE VENTA: Hay {len(proximos)} "
                    "medicamento(s) que vencerán dentro de 30 días."
                )

                columnas_prioridad = [
                    columna for columna in [
                        "codigo",
                        "nombre",
                        "cantidad",
                        "vencimiento",
                        "Días para vencer"
                    ]
                    if columna in proximos.columns
                ]

                proximos_ordenados = proximos.copy()

                proximos_ordenados["_dias"] = (
                    proximos_ordenados["Días para vencer"]
                )

                proximos_ordenados = (
                    proximos_ordenados
                    .sort_values("_dias")
                    .drop(columns=["_dias"])
                )

                st.dataframe(
                    proximos_ordenados[columnas_prioridad],
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.success(
                    "No hay medicamentos próximos a vencer."
                )

            if not sin_fecha.empty:

                st.info(
                    "Hay medicamentos sin fecha de vencimiento "
                    "o con una fecha que necesita revisión."
                )

            # ==================================
            # INVENTARIO COMPLETO
            # ==================================

            st.divider()
            st.header("3. Listado completo de medicamentos")

            st.caption(
                "Los medicamentos se muestran ordenados "
                "desde el vencimiento más próximo."
            )

            st.dataframe(
                productos_ordenados,
                use_container_width=True,
                hide_index=True
            )

            # ==================================
            # PRODUCTOS CON POCAS EXISTENCIAS
            # ==================================

            st.divider()
            st.header("4. Productos con pocas existencias")

            bajos = productos[
                productos["cantidad"] <= 5
            ]

            if not bajos.empty:

                st.warning(
                    f"Hay {len(bajos)} medicamento(s) "
                    "con cinco unidades o menos."
                )

                st.dataframe(
                    bajos,
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.success(
                    "Todas las existencias están en buen nivel."
                )

        else:

            st.info(
                "Todavía no hay medicamentos registrados."
            )

    except Exception as error:

        st.error(
            f"Error al consultar inventario: {error}"
        )

    finally:

        conexion.close()