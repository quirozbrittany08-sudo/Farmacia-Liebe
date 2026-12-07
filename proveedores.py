import streamlit as st
import pandas as pd
import psycopg2
from database import conectar_db


def mostrar_proveedores():

    st.title("Gestión de Proveedores")
    st.subheader("Registro de distribuidores de medicamentos")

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

                conexion = conectar_db()
                cursor = conexion.cursor()

                try:

                    cursor.execute("""
                        INSERT INTO proveedores
                        (nombre, telefono, correo, direccion)
                        VALUES (%s, %s, %s, %s)
                    """, (
                        nombre.strip(),
                        telefono.strip(),
                        correo.strip(),
                        direccion.strip()
                    ))

                    conexion.commit()

                    st.success(
                        "¡Proveedor registrado correctamente!"
                    )

                except psycopg2.Error as error:

                    conexion.rollback()
                    st.error(
                        f"No se pudo registrar el proveedor: {error}"
                    )

                finally:

                    cursor.close()
                    conexion.close()

            else:

                st.warning(
                    "Debes ingresar el nombre del proveedor."
                )

    st.divider()

    st.subheader("Proveedores registrados")

    conexion = conectar_db()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            SELECT id, nombre, telefono, correo, direccion
            FROM proveedores
            ORDER BY id DESC
        """)

        resultados = cursor.fetchall()

        columnas = [
            descripcion[0]
            for descripcion in cursor.description
        ]

        datos = pd.DataFrame(
            resultados,
            columns=columnas
        )

    finally:

        cursor.close()
        conexion.close()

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

        st.info(
            "Todavía no hay proveedores registrados."
        )