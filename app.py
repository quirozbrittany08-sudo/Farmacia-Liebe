import streamlit as st
import sqlite3
import pandas as pd
from datetime import date, timedelta

from productos import mostrar_productos
from inventario import mostrar_inventario
from ventas import mostrar_ventas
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
# DISEÑO VISUAL FARMACIA LIEBE
# ==========================================

st.markdown("""
<style>

/* FONDO GENERAL */
.stApp {
    background-color: #F2F7FC;
}

/* BARRA LATERAL */
[data-testid="stSidebar"] {
    background: linear-gradient(
        180deg,
        #173B67 0%,
        #24598B 100%
    );
}

/* TEXTOS LATERALES */
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2 {
    color: #FFFFFF !important;
}

/* MENÚ DE NAVEGACIÓN */
[data-testid="stSidebar"] [data-testid="stRadio"] label {
    background-color: rgba(255,255,255,0.09);
    padding: 11px;
    border-radius: 10px;
    margin-bottom: 7px;
    font-weight: 600;
    color: #FFFFFF !important;
}

/* TEXTO DE LAS OPCIONES */
[data-testid="stSidebar"] [data-testid="stRadio"] p {
    color: #FFFFFF !important;
}

/* OPCIÓN SELECCIONADA */
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
    background-color: #398BCB;
}

/* BOTONES */
.stButton > button,
.stDownloadButton > button {
    background-color: #2878B8;
    color: white !important;
    border: none;
    border-radius: 9px;
    padding: 9px 16px;
    font-weight: 600;
}

/* EFECTO DE BOTONES */
.stButton > button:hover,
.stDownloadButton > button:hover {
    background-color: #173B67;
    color: white !important;
    border: none;
}

/* BOTÓN LATERAL */
[data-testid="stSidebar"] .stButton > button {
    background-color: #398BCB;
    color: white !important;
    width: 100%;
}

/* TÍTULOS */
h1, h2, h3 {
    color: #173B67 !important;
}

/* TARJETAS DE MÉTRICAS */
[data-testid="stMetric"] {
    background-color: #FFFFFF;
    border: 1px solid #D6E7F6;
    padding: 18px;
    border-radius: 14px;
    box-shadow: 0 2px 8px rgba(23,59,103,0.07);
}

/* FORMULARIOS */
[data-testid="stForm"] {
    background-color: #FFFFFF;
    padding: 20px;
    border: 1px solid #D6E7F6;
    border-radius: 14px;
}

/* TABLAS */
[data-testid="stDataFrame"] {
    border: 1px solid #D6E7F6;
    border-radius: 10px;
}

/* SEPARADORES */
hr {
    border-color: #C9DFF1;
}

/* CAMPOS DE ENTRADA */
.stTextInput input,
.stNumberInput input,
.stDateInput input {
    border-radius: 8px;
}

/* MENSAJES */
[data-testid="stAlert"] {
    border-radius: 10px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# CONSULTAS PARA EL PANEL PRINCIPAL
# ==========================================

def obtener_datos_inicio():

    conexion = sqlite3.connect("farmacia.db")

    try:

        tablas = pd.read_sql_query("""
            SELECT name FROM sqlite_master
            WHERE type = 'table'
        """, conexion)["name"].tolist()

        # PRODUCTOS
        productos = pd.DataFrame()

        if "productos" in tablas:
            productos = pd.read_sql_query(
                "SELECT * FROM productos",
                conexion
            )

        total_productos = len(productos)

        existencias_bajas = 0
        vencidos = 0
        proximos_vencer = 0

        if not productos.empty:

            if "cantidad" in productos.columns:
                existencias_bajas = int(
                    (productos["cantidad"] <= 5).sum()
                )

            if "vencimiento" in productos.columns:

                fechas = pd.to_datetime(
                    productos["vencimiento"],
                    errors="coerce"
                ).dt.date

                hoy = date.today()

                vencidos = sum(
                    1 for fecha in fechas
                    if pd.notna(fecha) and fecha < hoy
                )

                proximos_vencer = sum(
                    1 for fecha in fechas
                    if pd.notna(fecha)
                    and hoy <= fecha <= hoy + timedelta(days=30)
                )

        # VENTAS
        ventas_hoy = 0.0
        ventas_mes = 0.0
        facturas_hoy = 0
        ventas_recientes = pd.DataFrame()
        ventas_grafico = pd.DataFrame()

        hoy = date.today()
        fecha_hoy = hoy.isoformat()
        inicio_mes = hoy.replace(day=1).isoformat()

        if "ventas" in tablas:

            ventas_hoy = pd.read_sql_query("""
                SELECT COALESCE(SUM(total), 0) AS total
                FROM ventas
                WHERE date(fecha) = date(?)
            """, conexion, params=(fecha_hoy,)).iloc[0]["total"]

            ventas_mes = pd.read_sql_query("""
                SELECT COALESCE(SUM(total), 0) AS total
                FROM ventas
                WHERE date(fecha) >= date(?)
                  AND date(fecha) <= date(?)
            """, conexion, params=(inicio_mes, fecha_hoy)).iloc[0]["total"]

            ventas_recientes = pd.read_sql_query("""
                SELECT
                    fecha AS 'Fecha',
                    nombre AS 'Medicamento',
                    cantidad AS 'Cantidad',
                    total AS 'Total',
                    factura_id AS 'Factura'
                FROM ventas
                ORDER BY id DESC
                LIMIT 8
            """, conexion)

            # VENTAS DE LOS ÚLTIMOS 7 DÍAS
            datos_grafico = pd.read_sql_query("""
                SELECT
                    date(fecha) AS fecha,
                    SUM(total) AS total
                FROM ventas
                WHERE date(fecha) >= date(?)
                  AND date(fecha) <= date(?)
                GROUP BY date(fecha)
                ORDER BY date(fecha)
            """, conexion, params=(
                (hoy - timedelta(days=6)).isoformat(),
                fecha_hoy
            ))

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
                ] = float(fila["total"])

        # FACTURAS
        facturas_recientes = pd.DataFrame()
        pagos_hoy = pd.DataFrame()

        if "facturas" in tablas:

            facturas_hoy = pd.read_sql_query("""
                SELECT COUNT(*) AS total
                FROM facturas
                WHERE date(fecha) = date(?)
            """, conexion, params=(fecha_hoy,)).iloc[0]["total"]

            facturas_recientes = pd.read_sql_query("""
                SELECT
                    factura_id AS 'Factura',
                    fecha AS 'Fecha',
                    COALESCE(cliente, 'Cliente general') AS 'Cliente',
                    metodo_pago AS 'Forma de pago',
                    total AS 'Total'
                FROM facturas
                ORDER BY fecha DESC
                LIMIT 8
            """, conexion)

            pagos_hoy = pd.read_sql_query("""
                SELECT
                    metodo_pago,
                    SUM(total) AS total
                FROM facturas
                WHERE date(fecha) = date(?)
                GROUP BY metodo_pago
            """, conexion, params=(fecha_hoy,))

        return {
            "productos": total_productos,
            "bajas": existencias_bajas,
            "vencidos": vencidos,
            "proximos": proximos_vencer,
            "ventas_hoy": float(ventas_hoy or 0),
            "ventas_mes": float(ventas_mes or 0),
            "facturas_hoy": int(facturas_hoy),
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
# MENÚ LATERAL MODERNO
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

    st.markdown(
        f"👤 Usuario: **{nombre}**"
    )

    st.markdown(
        f"🔐 Rol: **{rol}**"
    )

    st.markdown("---")

    if rol == "Administrador":

        opciones = {
            "🏠  Inicio": "Inicio",
            "🛒  Punto de Venta": "Punto de Venta",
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

    if st.button("🚪 Cerrar sesión", use_container_width=True):
        cerrar_sesion()


# ==========================================
# ENCABEZADO PRINCIPAL
# ==========================================

st.title("💊 FARMACIA LIEBE")
st.subheader("Sistema de Punto de Venta e Inventario")


# ==========================================
# INICIO - PANEL DE CONTROL
# ==========================================

if opcion == "Inicio":

    st.title("📊 Panel principal")

    st.write(
        f"Bienvenido, {nombre}. "
        "Aquí puedes consultar los movimientos de Farmacia Liebe."
    )

    datos = obtener_datos_inicio()

    st.caption(
        f"Resumen actualizado: {date.today().strftime('%d/%m/%Y')}"
    )

    # PRIMERA FILA DE INDICADORES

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

    # SEGUNDA FILA DE INDICADORES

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

    # MOVIMIENTOS DE VENTAS

    st.subheader("📈 Movimientos de ventas")

    if not datos["grafico"].empty:

        st.write("Ventas registradas durante los últimos 7 días.")

        st.bar_chart(
            datos["grafico"].set_index("Fecha"),
            y="Ventas",
            use_container_width=True
        )

    else:

        st.info("Todavía no hay movimientos de ventas.")

    # FORMAS DE PAGO

    st.subheader("💳 Formas de pago de hoy")

    if not datos["pagos"].empty:

        columnas_pago = st.columns(
            max(1, len(datos["pagos"]))
        )

        for i, (_, pago) in enumerate(
            datos["pagos"].iterrows()
        ):

            columnas_pago[i].metric(
                pago["metodo_pago"],
                f"C$ {pago['total']:,.2f}"
            )

    else:

        st.info("Todavía no hay pagos registrados hoy.")

    st.divider()

    # ALERTAS DEL INVENTARIO

    st.subheader("🔔 Alertas del inventario")

    col_a, col_b = st.columns(2)

    with col_a:

        if datos["vencidos"] > 0:

            st.error(
                f"🔴 Hay {datos['vencidos']} "
                "medicamento(s) vencido(s)."
            )

        else:

            st.success("No hay medicamentos vencidos.")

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

    # ÚLTIMAS FACTURAS

    st.subheader("🧾 Últimas facturas")

    if not datos["facturas_recientes"].empty:

        st.dataframe(
            datos["facturas_recientes"],
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("Todavía no hay facturas registradas.")

    # ÚLTIMOS MOVIMIENTOS DE VENTAS

    st.subheader("🛒 Últimos movimientos de ventas")

    if not datos["ventas_recientes"].empty:

        st.dataframe(
            datos["ventas_recientes"],
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("Todavía no hay ventas registradas.")

    st.success(
        "Panel de control de Farmacia Liebe actualizado."
    )


# ==========================================
# PUNTO DE VENTA
# ==========================================

elif opcion == "Punto de Venta":

    mostrar_ventas()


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