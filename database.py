import streamlit as st
import psycopg2


def conectar_db():
    try:
        conexion = psycopg2.connect(
            st.secrets["DB_CONNECTION"]
        )
        return conexion

    except Exception as error:
        st.error("No se pudo conectar con la base de datos.")
        raise error