import streamlit as st

st.set_page_config(
    page_title="GIGA SIGAA",
    layout="wide"
    #page_icon=favicon
)

def main():
    st.header("GIGA SIGAA", divider='blue')
    turma, aluno, evolucao = st.tabs(["Turma", "Aluno", "Evolução"])
    with turma:
        st.subheader("Turma")
        st.write("Conteúdo relacionado à turma.")
    with aluno:
        st.subheader("Aluno")
        st.write("Conteúdo relacionado ao aluno.")
    with evolucao:
        st.subheader("Evolução")
        st.write("Conteúdo relacionado à evolução do aluno.")

main()