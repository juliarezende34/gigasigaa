import streamlit as st
import os

st.set_page_config(layout="wide")

st.header("GIGA SIGAA", divider="blue")

st.text(
    "Se desejar, faça o upload de fotos dos alunos "
    "para personalizar as análises individual e de evolução."
)

fotos_alunos = st.file_uploader(
    "Faça o upload de uma pasta com as fotos dos alunos (opcional)",
    accept_multiple_files="directory",
    type=["jpg", "png"],
    help="As imagens devem estar dentro de uma única pasta. "
         "Tipos de arquivo aceitos: .jpg e .png"
)

col1, col2 = st.columns(2)

with col1:
    if st.button("📷 Enviar fotos", use_container_width=True):
        if fotos_alunos:
            st.session_state["fotos_dict"] = {
                os.path.basename(foto.name): foto
                for foto in fotos_alunos
            }

            st.session_state["upload_fotos"] = True
            st.toast("🎉 Fotos carregadas com sucesso!", duration='long')
            st.rerun()
        else:
            st.warning("Selecione uma pasta com fotos.")

with col2:
    if st.button("⏭️ Pular", use_container_width=True):
        st.session_state["upload_fotos"] = True
        st.rerun()