import streamlit as st
from database import conectar_db

st.title("Prueba de conexión Supabase")

try:
    conexion = conectar_db()
    st.success("¡Conexión con Supabase exitosa!")
    conexion.close()
except Exception:
    st.error("No se pudo conectar. Revisaremos la configuración.")