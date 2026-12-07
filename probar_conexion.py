import streamlit as st
import psycopg2

st.set_page_config(
    page_title="Conexión Supabase",
    page_icon="💊"
)

st.title("💊 FARMACIA LIEBE")
st.subheader("Prueba de conexión con Supabase")

try:
    conexion = psycopg2.connect(
        st.secrets["DB_CONNECTION"],
        connect_timeout=15,
        sslmode="require"
    )

    cursor = conexion.cursor()

    cursor.execute("SELECT version();")
    resultado = cursor.fetchone()

    st.success("¡Conexión exitosa con Supabase!")

    st.write("Base de datos:", "PostgreSQL")
    st.write("Estado:", "Conectado correctamente")

    cursor.close()
    conexion.close()

except KeyError:
    st.error("No se encontró DB_CONNECTION en secrets.toml")

except Exception as error:
    st.error("No se pudo conectar con Supabase.")
    st.write("Tipo de error:", type(error).__name__)
    st.write("Detalle:", str(error))