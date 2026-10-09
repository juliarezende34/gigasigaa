import streamlit as st
import plotly.express as px
import seaborn as sns
import matplotlib.pyplot as plt

st.header("Análise geral da turma", divider='blue')

def grafico_notas_por_disciplina(notas):
    notas_por_disciplina = notas.groupby('Disciplina')['Nota'].mean().reset_index()
    st.markdown(f"**Média por disciplina:**")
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
    st.markdown(f"**Média por aluno:**")
    st.plotly_chart(fig, use_container_width=True, height=400)

def grafico_notas_por_aluno_uma_disciplina(notas, disciplina):
    notas_filtradas = notas[notas['Disciplina'] == disciplina]
    notas_por_aluno = notas_filtradas.groupby('Nome do Aluno')['Nota'].mean().reset_index()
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
    st.markdown(f"**Média por aluno na disciplina {disciplina}:**")
    st.plotly_chart(fig, use_container_width=True, height=400)

@st.cache_data
def criar_figura_heatmap(df):
    pivot = df.pivot(index="Nome do Aluno", columns="Disciplina", values="Nota")

    # Criar a figura explicitamente para poder retorná-la
    fig, ax = plt.subplots(figsize=(24, 12))

    sns.heatmap(
        pivot,
        cmap="RdYlGn",  # vermelho → amarelo → verde
        annot=True,  # mostra os valores
        fmt=".1f",  # formato das notas
        cbar_kws={"label": "Nota"},
        ax=ax,  # plota o heatmap dentro do eixo correto
    )

    return fig  # Retorna o objeto do gráfico criado

def heatmap(df):
    # Busca o gráfico do cache (rápido) ou cria se o df mudou
    fig = criar_figura_heatmap(df)

    # Exibe o gráfico na tela
    st.pyplot(fig)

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
        st.markdown(f"**Ano da Turma:**<br>{info_turma['Ano da Turma'][0]}º", unsafe_allow_html=True)
    
    disciplinas = notas['Disciplina'].unique()
    disciplina_selecionada = st.selectbox("Selecione a disciplina", disciplinas, index=None,placeholder="Selecione uma disciplina",label_visibility='hidden', width=500)    

    a, b, c, d = st.columns(4)

    a.metric("Número de alunos", notas['Matricula'].nunique(), border=True)
    b.metric("Média geral da turma", round(notas['Nota'].mean(),1), border=True)

    st.markdown("[Clique aqui](#tabela-assistencia) para adicionar os dados de assitência estudantil.")

    if disciplina_selecionada:
        media_disciplina = round(notas[notas['Disciplina'] == disciplina_selecionada]['Nota'].mean(),1)
        c.metric(f"Média da turma em {disciplina_selecionada}", media_disciplina, border=True)

    st.divider()

    col7, col8 = st.columns(2)
    with col7:
        grafico_notas_por_disciplina(notas)
    with col8:
        if disciplina_selecionada:
            grafico_notas_por_aluno_uma_disciplina(notas, disciplina_selecionada)
        else:
            grafico_notas_por_aluno(notas)

    st.divider()

    heatmap(notas)

    st.divider()
    notas_aux = notas[['Matricula', 'Nome do Aluno','Disciplina', 'Nota']]
    if disciplina_selecionada:
        st.markdown(f"**Dados da turma - Disciplina filtrada: {disciplina_selecionada}**")
        st.dataframe(notas_aux[notas_aux['Disciplina'] == disciplina_selecionada], use_container_width=True)
    else:
        st.markdown(f"**Dados da turma:**")
        st.dataframe(notas_aux, use_container_width=True)

    st.divider()

    def aplicar_edicoes_assistencia():
        mudancas = st.session_state["_editor_assistencia"]
        df = st.session_state["info_alunos_dados"]

        for linha, edicao in mudancas["edited_rows"].items():
            for coluna, novo_valor in edicao.items():
                df.loc[linha, coluna] = novo_valor

        st.session_state["info_alunos_dados"] = df


    if "info_alunos_dados" not in st.session_state:
        info_alunos = notas[["Matricula", "Nome do Aluno", "Total Faltas"]].copy()
        info_alunos["NAAPI"] = False
        info_alunos["Assistência estudantil"] = False
        info_alunos.drop_duplicates(inplace=True)
        info_alunos.reset_index(drop=True, inplace=True)
        st.session_state["info_alunos_dados"] = info_alunos

    st.markdown(f"**Dados sobre assistência dos alunos:**")
    st.markdown("<div id='tabela-assistencia'></div>", unsafe_allow_html=True)

    st.data_editor(
        st.session_state["info_alunos_dados"],
        disabled=["Matricula", "Nome do Aluno", "Total Faltas"],
        key="_editor_assistencia",
        on_change=aplicar_edicoes_assistencia,
    )

else:
    st.warning("Faça o upload do arquivo para visualizar as análises da turma.")
