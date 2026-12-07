import streamlit as st
import pandas as pd
from datetime import date, timedelta

from database import conectar_db
from productos import mostrar_productos
from inventario import mostrar_inventario
from ventas import mostrar_ventas, mostrar_historial_anulacion
from proveedores import mostrar_proveedores
from reportes import mostrar_reportes
from usuarios import mostrar_login, cerrar_sesion, mostrar_usuarios


# ==========================================
# CONFIGURACIÓN GENERAL
# ==========================================

st.set_page_config(
    page_title="Farmacia Liebe",
    page_icon="💊",
    layout="wide"
)


# ==========================================
# DISEÑO VISUAL
# ==========================================

st.markdown("""
<style>
.stApp {
    background-color: #F2F7FC;
}

[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #173B67 0%, #24598B 100%);
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2 {
    color: #FFFFFF !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label {
    background-color: rgba(255,255,255,0.09);
    padding: 11px;
    border-radius: 10px;
    margin-bottom: 7px;
    font-weight: 600;
    color: #FFFFFF !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] p {
    color: #FFFFFF !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
    background-color: #398BCB;
}

.stButton > button,
.stDownloadButton > button {
    background-color: #2878B8;
    color: white !important;
    border: none;
    border-radius: 9px;
    padding: 9px 16px;
    font-weight: 600;
}

.stButton > button:hover,
.stDownloadButton > button:hover {
    background-color: #173B67;
    color: white !important;
}

[data-testid="stSidebar"] .stButton > button {
    background-color: #398BCB;
    color: white !important;
    width: 100%;
}

h1, h2, h3 {
    color: #173B67 !important;
}

[data-testid="stMetric"] {
    background-color: #FFFFFF;
    border: 1px solid #D6E7F6;
    padding: 18px;
    border-radius: 14px;
    box-shadow: 0 2px 8px rgba(23,59,103,0.07);
}

[data-testid="stForm"] {
    background-color: #FFFFFF;
    padding: 20px;
    border: 1px solid #D6E7F6;
    border-radius: 14px;
}

[data-testid="stDataFrame"] {
    border: 1px solid #D6E7F6;
    border-radius: 10px;
}

hr {
    border-color: #C9DFF1;
}

.stTextInput input,
.stNumberInput input,
.stDateInput input {
    border-radius: 8px;
}

[data-testid="stAlert"] {
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)


# ==========================================
# CONSULTAS A SUPABASE
# ==========================================

def consultar_dataframe(conexion, consulta, parametros=None):

    cursor = conexion.cursor()

    try:
        cursor.execute(consulta, parametros or ())

        filas = cursor.fetchall()

        columnas = [
            columna[0]
            for columna in cursor.description
        ]

        return pd.DataFrame(
            filas,
            columns=columnas
        )

    finally:
        cursor.close()


# ==========================================
# OBTENER DATOS DEL PANEL PRINCIPAL
# ==========================================

def obtener_datos_inicio():

    conexion = conectar_db()

    try:

        hoy = date.today()
        fecha_hoy = hoy.isoformat()
        inicio_mes = hoy.replace(day=1).isoformat()
        inicio_semana = (hoy - timedelta(days=6)).isoformat()

        # ==================================
        # FILTRO GENERAL DE FACTURAS ACTIVAS
        # ==================================

        filtro_activa = """
            UPPER(TRIM(COALESCE(estado, 'ACTIVA'))) <> 'ANULADA'
        """

        # ==================================
        # PRODUCTOS
        # ==================================

        productos = consultar_dataframe(
            conexion,
            "SELECT * FROM productos"
        )

        total_productos = len(productos)
        existencias_bajas = 0
        vencidos = 0
        proximos_vencer = 0

        if not productos.empty:

            if "cantidad" in productos.columns:

                existencias_bajas = int(
                    (
                        pd.to_numeric(
                            productos["cantidad"],
                            errors="coerce"
                        ).fillna(0) <= 5
                    ).sum()
                )

            if "vencimiento" in productos.columns:

                fechas = pd.to_datetime(
                    productos["vencimiento"],
                    errors="coerce"
                ).dt.date

                vencidos = sum(
                    1 for fecha in fechas
                    if fecha is not None
                    and not pd.isna(fecha)
                    and fecha < hoy
                )

                proximos_vencer = sum(
                    1 for fecha in fechas
                    if fecha is not None
                    and not pd.isna(fecha)
                    and hoy <= fecha <= hoy + timedelta(days=30)
                )

        # ==================================
        # FACTURAS ACTIVAS DE HOY
        # ==================================

        resultado_facturas = consultar_dataframe(
            conexion,
            f"""
            SELECT COUNT(*) AS total
            FROM facturas
            WHERE fecha::date = %s::date
              AND {filtro_activa}
            """,
            (fecha_hoy,)
        )

        facturas_hoy = int(
            resultado_facturas.iloc[0]["total"] or 0
        )

        # ==================================
        # INGRESOS ACTIVOS DE HOY
        # ==================================

        resultado_ventas_hoy = consultar_dataframe(
            conexion,
            f"""
            SELECT COALESCE(SUM(total), 0) AS total
            FROM facturas
            WHERE fecha::date = %s::date
              AND {filtro_activa}
            """,
            (fecha_hoy,)
        )

        ventas_hoy = float(
            resultado_ventas_hoy.iloc[0]["total"] or 0
        )

        # ==================================
        # INGRESOS ACTIVOS DEL MES
        # ==================================

        resultado_ventas_mes = consultar_dataframe(
            conexion,
            f"""
            SELECT COALESCE(SUM(total), 0) AS total
            FROM facturas
            WHERE fecha::date >= %s::date
              AND fecha::date <= %s::date
              AND {filtro_activa}
            """,
            (inicio_mes, fecha_hoy)
        )

        ventas_mes = float(
            resultado_ventas_mes.iloc[0]["total"] or 0
        )

        # ==================================
        # ÚLTIMAS FACTURAS ACTIVAS
        # ==================================

        facturas_recientes = consultar_dataframe(
            conexion,
            f"""
            SELECT
                factura_id AS "Factura",
                fecha AS "Fecha",
                COALESCE(cliente, 'Cliente general') AS "Cliente",
                metodo_pago AS "Forma de pago",
                total AS "Total"
            FROM facturas
            WHERE {filtro_activa}
            ORDER BY fecha DESC
            LIMIT 8
            """
        )

        # ==================================
        # FORMAS DE PAGO ACTIVAS DE HOY
        # ==================================

        pagos_hoy = consultar_dataframe(
            conexion,
            f"""
            SELECT
                metodo_pago,
                SUM(total) AS total
            FROM facturas
            WHERE fecha::date = %s::date
              AND {filtro_activa}
            GROUP BY metodo_pago
            ORDER BY metodo_pago
            """,
            (fecha_hoy,)
        )

        # ==================================
        # VENTAS ACTIVAS POR DÍA
        # ==================================

        datos_grafico = consultar_dataframe(
            conexion,
            f"""
            SELECT
                fecha::date AS fecha,
                SUM(total) AS total
            FROM facturas
            WHERE fecha::date >= %s::date
              AND fecha::date <= %s::date
              AND {filtro_activa}
            GROUP BY fecha::date
            ORDER BY fecha::date
            """,
            (inicio_semana, fecha_hoy)
        )

        fechas_ultimos_dias = pd.date_range(
            end=hoy,
            periods=7
        )

        ventas_grafico = pd.DataFrame({
            "Fecha": fechas_ultimos_dias.strftime("%d/%m"),
            "Ventas": 0.0
        })

        for _, fila in datos_grafico.iterrows():

            fecha_fila = pd.to_datetime(
                fila["fecha"]
            ).strftime("%d/%m")

            ventas_grafico.loc[
                ventas_grafico["Fecha"] == fecha_fila,
                "Ventas"
            ] = float(fila["total"] or 0)

        # ==================================
        # ÚLTIMOS MOVIMIENTOS ACTIVOS
        # ==================================

        ventas_recientes = consultar_dataframe(
            conexion,
            """
            SELECT
                v.fecha AS "Fecha",
                v.nombre AS "Medicamento",
                v.cantidad AS "Cantidad",
                v.total AS "Total",
                v.factura_id AS "Factura"
            FROM ventas v
            INNER JOIN facturas f
                ON f.factura_id = v.factura_id
            WHERE UPPER(TRIM(COALESCE(f.estado, 'ACTIVA')))
                  <> 'ANULADA'
            ORDER BY v.id DESC
            LIMIT 8
            """
        )

        # ==================================
        # DEVOLVER DATOS DEL PANEL
        # ==================================

        return {
            "productos": total_productos,
            "bajas": existencias_bajas,
            "vencidos": vencidos,
            "proximos": proximos_vencer,
            "ventas_hoy": ventas_hoy,
            "ventas_mes": ventas_mes,
            "facturas_hoy": facturas_hoy,
            "ventas_recientes": ventas_recientes,
            "facturas_recientes": facturas_recientes,
            "grafico": ventas_grafico,
            "pagos": pagos_hoy
        }

    finally:
        conexion.close()


# ==========================================
# VERIFICAR INICIO DE SESIÓN
# ==========================================

if not st.session_state.get("autenticado", False):

    mostrar_login()
    st.stop()


nombre = st.session_state.get("nombre_usuario", "")
rol = st.session_state.get("rol", "")


# ==========================================
# MENÚ LATERAL
# ==========================================

with st.sidebar:

    st.markdown("""
        <div style="text-align:center; padding:10px 0 18px 0;">
            <div style="font-size:42px;">💊</div>
            <h2 style="color:white; margin:0;">FARMACIA LIEBE</h2>
            <p style="color:#C8E2F8; font-size:12px;">
                SISTEMA DE GESTIÓN
            </p>
        </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown(f"👤 Usuario: **{nombre}**")
    st.markdown(f"🔐 Rol: **{rol}**")
    st.markdown("---")

    if rol == "Administrador":

        opciones = {
            "🏠  Inicio": "Inicio",
            "🛒  Punto de Venta": "Punto de Venta",
            "📑  Historial y reversión de ventas": "Historial y reversión de ventas",
            "📦  Inventario": "Inventario",
            "💊  Productos": "Productos",
            "🚚  Proveedores": "Proveedores",
            "📊  Reportes": "Reportes",
            "👥  Usuarios": "Usuarios"
        }

    elif rol == "Vendedor":

        opciones = {
            "🛒  Punto de Venta": "Punto de Venta"
        }

    elif rol == "Encargado de inventario":

        opciones = {
            "🏠  Inicio": "Inicio",
            "📦  Inventario": "Inventario",
            "💊  Productos": "Productos"
        }

    else:

        st.error("El tipo de usuario no es válido.")
        cerrar_sesion()
        st.stop()

    seleccion = st.radio(
        "MENÚ PRINCIPAL",
        list(opciones.keys()),
        label_visibility="visible"
    )

    opcion = opciones[seleccion]

    st.markdown("---")

    if st.button(
        "🚪 Cerrar sesión",
        use_container_width=True
    ):
        cerrar_sesion()


# ==========================================
# ENCABEZADO
# ==========================================

st.title("💊 FARMACIA LIEBE")
st.subheader("Sistema de Punto de Venta e Inventario")


# ==========================================
# INICIO
# ==========================================

if opcion == "Inicio":

    st.title("📊 Panel principal")

    st.write(
        f"Bienvenido, {nombre}. "
        "Aquí puedes consultar los movimientos de Farmacia Liebe."
    )

    try:

        datos = obtener_datos_inicio()

    except Exception as error:

        st.error(
            "No se pudieron cargar los datos del panel principal."
        )

        st.caption(f"Detalle técnico: {error}")
        st.stop()

    st.caption(
        f"Resumen actualizado: {date.today().strftime('%d/%m/%Y')}"
    )

    st.subheader("Resumen general")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "💊 Productos registrados",
        datos["productos"]
    )

    col2.metric(
        "💰 Ventas de hoy",
        f"C$ {datos['ventas_hoy']:,.2f}"
    )

    col3.metric(
        "🧾 Facturas de hoy",
        datos["facturas_hoy"]
    )

    col4, col5, col6 = st.columns(3)

    col4.metric(
        "📈 Ventas del mes",
        f"C$ {datos['ventas_mes']:,.2f}"
    )

    col5.metric(
        "🟠 Próximos a vencer",
        datos["proximos"]
    )

    col6.metric(
        "📦 Existencias bajas",
        datos["bajas"]
    )

    st.divider()

    # ==================================
    # GRÁFICO DE VENTAS
    # ==================================

    st.subheader("📈 Movimientos de ventas")

    st.write(
        "Ventas válidas durante los últimos 7 días."
    )

    st.bar_chart(
        datos["grafico"].set_index("Fecha"),
        y="Ventas",
        use_container_width=True
    )

    # ==================================
    # FORMAS DE PAGO
    # ==================================

    st.subheader("💳 Formas de pago de hoy")

    if not datos["pagos"].empty:

        columnas_pago = st.columns(
            max(1, len(datos["pagos"]))
        )

        for i, (_, pago) in enumerate(
            datos["pagos"].iterrows()
        ):

            columnas_pago[i].metric(
                str(pago["metodo_pago"]),
                f"C$ {float(pago['total'] or 0):,.2f}"
            )

    else:

        st.info(
            "Todavía no hay pagos registrados hoy."
        )

    st.divider()

    # ==================================
    # ALERTAS DE INVENTARIO
    # ==================================

    st.subheader("🔔 Alertas del inventario")

    col_a, col_b = st.columns(2)

    with col_a:

        if datos["vencidos"] > 0:

            st.error(
                f"🔴 Hay {datos['vencidos']} "
                "medicamento(s) vencido(s)."
            )

        else:

            st.success(
                "No hay medicamentos vencidos."
            )

        if datos["proximos"] > 0:

            st.warning(
                f"🟠 Hay {datos['proximos']} "
                "medicamento(s) próximos a vencer "
                "en los siguientes 30 días."
            )

        else:

            st.success(
                "No hay medicamentos próximos a vencer."
            )

    with col_b:

        if datos["bajas"] > 0:

            st.warning(
                f"📦 Hay {datos['bajas']} producto(s) "
                "con 5 unidades o menos."
            )

        else:

            st.success(
                "No hay productos con existencias bajas."
            )

    st.divider()

    # ==================================
    # ÚLTIMAS FACTURAS ACTIVAS
    # ==================================

    st.subheader("🧾 Últimas facturas activas")

    if not datos["facturas_recientes"].empty:

        st.dataframe(
            datos["facturas_recientes"],
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "Todavía no hay facturas activas registradas."
        )

    # ==================================
    # ÚLTIMOS MOVIMIENTOS ACTIVOS
    # ==================================

    st.subheader("🛒 Últimos movimientos de ventas")

    if not datos["ventas_recientes"].empty:

        st.dataframe(
            datos["ventas_recientes"],
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "Todavía no hay ventas activas registradas."
        )

    st.success(
        "Panel de control de Farmacia Liebe actualizado."
    )


# ==========================================
# PUNTO DE VENTA
# ==========================================

elif opcion == "Punto de Venta":

    mostrar_ventas()


# ==========================================
# HISTORIAL Y REVERSIÓN DE VENTAS
# ==========================================

elif opcion == "Historial y reversión de ventas":

    st.title("📑 Historial y reversión de ventas")

    st.write(
        "Consulta las ventas realizadas y reversa una factura "
        "cuando sea necesario. Las ventas anuladas no se "
        "contabilizan como ingresos."
    )

    mostrar_historial_anulacion()


# ==========================================
# INVENTARIO
# ==========================================

elif opcion == "Inventario":

    mostrar_inventario()


# ==========================================
# PRODUCTOS
# ==========================================

elif opcion == "Productos":

    mostrar_productos()


# ==========================================
# PROVEEDORES
# ==========================================

elif opcion == "Proveedores":

    mostrar_proveedores()


# ==========================================
# REPORTES
# ==========================================

elif opcion == "Reportes":

    mostrar_reportes()


# ==========================================
# USUARIOS
# ==========================================

elif opcion == "Usuarios":

    mostrar_usuarios()