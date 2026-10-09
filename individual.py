import streamlit as st
import plotly.express as px
import seaborn as sns
import matplotlib.pyplot as plt

st.header("Análise individual", divider='blue')

def notas_por_disciplina_aluno(notas, aluno):
    notas_aluno = notas[notas['Nome do Aluno'] == aluno]
    notas_por_disciplina = notas_aluno.groupby('Disciplina')['Nota'].mean().reset_index()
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
        text="Nota",
        color="Nota",  # aplica cor baseada na nota
        color_continuous_scale="RdYlGn"  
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

if 'notas' in st.session_state and 'info_turma' in st.session_state:
    notas = st.session_state.get('notas')
    info_turma = st.session_state.get('info_turma')

    #----------------------------------------------------------------------------------------------------------------------------------
    # Quando processar mais de um arquivo, colocar aqui um filtro para selecionar a turma, ou seja, o arquivo que se deseja analisar.
    #----------------------------------------------------------------------------------------------------------------------------------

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
        st.markdown(f"**Ano da Turma:**<br>{info_turma['Ano da Turma'][0]}º", unsafe_allow_html=True)

    with st.container(horizontal = True):
        alunos = notas['Nome do Aluno'].unique()
        aluno_selecionado = st.selectbox("Selecione o aluno", alunos, index=None,placeholder="Selecione um aluno",label_visibility='hidden', width=350)    

        disciplinas = notas['Disciplina'].unique()
        disciplina_selecionada = st.selectbox("Selecione a disciplina", disciplinas, index=None,placeholder="Selecione uma disciplina",label_visibility='hidden', width=350)

    with st.container(horizontal = True):   
        if aluno_selecionado:
            fotos_dict = st.session_state.get("fotos_dict", {})
            if fotos_dict:
                foto = fotos_dict.get(f'{aluno_selecionado}.png')
                if foto is not None:
                    st.image(foto, width=150)
                else:
                    st.warning("Foto não encontrada.")

            st.metric("Média geral do aluno", round(notas[notas['Nome do Aluno'] == aluno_selecionado]['Nota'].mean(),1), border=True, width=200)

            if disciplina_selecionada:
                media_disciplina = round(notas[(notas['Nome do Aluno'] == aluno_selecionado) & (notas['Disciplina'] == disciplina_selecionada)]['Nota'].mean(),1)
                st.metric(f"Média do aluno em {disciplina_selecionada}", media_disciplina, border=True, width='content')    

            
    st.divider()
    if aluno_selecionado:
        if 'info_alunos_dados' in st.session_state:
            assistencia = st.session_state["info_alunos_dados"]
            naapi = assistencia.loc[assistencia['Nome do Aluno'] == aluno_selecionado, "NAAPI"].iloc[0]
            assistencia_estudantil = assistencia.loc[assistencia['Nome do Aluno'] == aluno_selecionado, 'Assistência estudantil'].iloc[0]

            if naapi or assistencia_estudantil:
                if naapi:
                    st.text("Este aluno é assistido pelo NAAPI.")
                if assistencia_estudantil:
                    st.text("Este aluno participa do programa de assistência estudantil.")
                st.divider()

            notas_por_disciplina_aluno(notas, aluno_selecionado)
    else:
        st.warning("⚠ Selecione um aluno para visualizar as análises individuais.")    