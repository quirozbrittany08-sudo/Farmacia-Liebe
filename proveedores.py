import streamlit as st
import sqlite3
import pandas as pd

def mostrar_proveedores():
    st.title("Gestión de Proveedores")
    st.subheader("Registro de distribuidores de medicamentos")

    conexion = sqlite3.connect("farmacia.db")

    cursor = conexion.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS proveedores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            telefono TEXT,
            correo TEXT,
            direccion TEXT
        )
    """)

    conexion.commit()

    st.subheader("Registrar nuevo proveedor")

    with st.form("formulario_proveedor"):

        nombre = st.text_input("Nombre de la empresa o proveedor")
        telefono = st.text_input("Número telefónico")
        correo = st.text_input("Correo electrónico")
        direccion = st.text_area("Dirección")

        guardar = st.form_submit_button(
            "GUARDAR PROVEEDOR"
        )

        if guardar:

            if nombre.strip():

                cursor.execute("""
                    INSERT INTO proveedores
                    (nombre, telefono, correo, direccion)
                    VALUES (?, ?, ?, ?)
                """, (
                    nombre.strip(),
                    telefono.strip(),
                    correo.strip(),
                    direccion.strip()
                ))

                conexion.commit()

                st.success("¡Proveedor registrado correctamente!")

            else:
                st.warning("Debes ingresar el nombre del proveedor.")

    st.divider()

    st.subheader("Proveedores registrados")

    datos = pd.read_sql_query(
        "SELECT * FROM proveedores ORDER BY id DESC",
        conexion
    )

    if not datos.empty:

        st.dataframe(
            datos,
            use_container_width=True,
            hide_index=True
        )

        st.metric(
            "Total de proveedores",
            len(datos)
        )

    else:
        st.info("Todavía no hay proveedores registrados.")

    conexion.close()