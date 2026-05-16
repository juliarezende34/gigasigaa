import streamlit as st
import plotly.express as px

st.header("Análise geral da turma", divider='blue')

def grafico_notas_por_disciplina(notas):
    notas_por_disciplina = notas.groupby('Disciplina')['Nota'].mean().reset_index()
    st.text("Média por disciplina:")
    notas_por_disciplina = notas_por_disciplina.sort_values(
        by="Nota",
        ascending=True
    )

    # Cria gráfico
    fig = px.bar(
        notas_por_disciplina,
        x="Nota",
        y="Disciplina",
        orientation="h",
        text="Nota"
    )

    fig.update_traces(
        texttemplate='%{text:.1f}',
        textposition='outside'
    )

    # Ajustes visuais
    fig.update_layout(
        height=700,
        yaxis=dict(automargin=True),
    )

    # Exibe no Streamlit
    st.plotly_chart(fig, use_container_width=True, height=400)

def grafico_notas_por_aluno(notas):
    notas_por_aluno = notas.groupby('Nome do Aluno')['Nota'].mean().reset_index()
    notas_por_aluno = notas_por_aluno.sort_values(
        by="Nome do Aluno",
        ascending=True
    )

    # Cria gráfico
    fig = px.bar(
        notas_por_aluno,
        x="Nome do Aluno",
        y="Nota",
        orientation="v",
        text="Nota"
    )

    fig.update_traces(
        texttemplate='%{text:.1f}',
        textposition='outside'
    )

    # Ajustes visuais
    fig.update_layout(
        height=700,
        yaxis=dict(automargin=True),
    )

    # Exibe no Streamlit
    st.text("Média por aluno:")
    st.plotly_chart(fig, use_container_width=True, height=400)

if 'notas' in st.session_state and 'info_turma' in st.session_state:
    notas = st.session_state.get('notas')
    info_turma = st.session_state.get('info_turma')

    col1, col2, col3, col4, col5, col6 = st.columns(6)

    with col1:
        st.markdown(f"**Nível:**<br>{info_turma['Nível'][0]}", unsafe_allow_html=True)

    with col2:
        st.markdown(f"**Turma:**<br>{info_turma['Turma:'][0]}", unsafe_allow_html=True)

    with col3:
        st.markdown(f"**Curso:**<br>{info_turma['Curso:'][0]}", unsafe_allow_html=True)

    with col4:
        st.markdown(f"**Etapa:**<br>{info_turma['Etapa:'][0]}", unsafe_allow_html=True)

    with col5:
        st.markdown(f"**Período Letivo:**<br>{info_turma['Período Letivo:'][0]}", unsafe_allow_html=True)

    with col6:
        st.markdown(f"**Ano da Turma:**<br>{info_turma['Ano da Turma'][0]}", unsafe_allow_html=True)

    a, b, c, d = st.columns(4)

    a.metric("Número de alunos", notas['Matricula'].nunique(), border=True)
    b.metric("Média da turma", round(notas['Nota'].mean(),1), border=True)

    disciplinas = notas['Disciplina'].unique()

    with c:
        disciplina_selecionada = st.selectbox("Selecione a disciplina", disciplinas, index=None,placeholder="Selecione uma disciplina",label_visibility='hidden')

    st.divider()

    col7, col8 = st.columns(2)
    with col7:
        grafico_notas_por_disciplina(notas)
    with col8:
        grafico_notas_por_aluno(notas)

    st.divider()

    st.dataframe(info_turma)

else:
    st.warning("Faça o upload do arquivo para visualizar as análises da turma.")
