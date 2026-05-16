import streamlit as st
import pandas as pd
from utils.processando_notas import processar_arquivo

st.set_page_config(layout="wide")

st.header("GIGA SIGAA", divider='blue')
st.text("Seja bem vindo(a) ao GIGA SIGAA! Para começar, faça o upload dos arquivos necessários para a análise de notas dos alunos.")

arquivo = st.file_uploader("Faça o upload do arquivo Excel", type=["xlsx"])

if arquivo is not None:
    
    with st.spinner("Processando..."):
        arquivo_df = pd.read_excel(arquivo)
        # Passa:
        # 1. DataFrame para pandas
        # 2. Upload original para openpyxl
        notas, info_turma = processar_arquivo(
            arquivo_df,
            arquivo
        )
        st.session_state['notas'] = notas
        st.session_state['info_turma'] = info_turma
    st.success("🎉 Arquivo carregado com sucesso! As análises já estão disponíveis nas suas respectivas páginas.")

    