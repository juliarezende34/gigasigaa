import streamlit as st

pages = {
    "Upload de Arquivos": [
        st.Page("upload.py", title="Upload", icon="📑"),
    ],
}
if st.session_state.get('notas') is not None:
    pages["Análises"] = [
        st.Page("turma.py", title="Turma", icon="📊"),
        st.Page("individual.py", title="Individual", icon="👤"),
        st.Page("evolucao.py", title="Evolução do aluno", icon="📈"),
    ]

pg = st.navigation(pages)
pg.run()