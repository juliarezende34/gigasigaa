import streamlit as st
import pandas as pd
import os
from utils.processando_notas import processar_arquivo

st.set_page_config(layout="wide")

st.header("GIGA SIGAA", divider='blue')
st.text("Seja bem vindo(a) ao GIGA SIGAA! Para começar, faça o upload dos arquivos necessários para a análise de notas dos alunos.")

@st.dialog("Instruções de Upload", icon="📑", width='medium', on_dismiss='rerun')
def show_instructions():
    st.write("1. Clique no botão 'Upload' para selecionar os arquivos.")
    st.write("2. Após a seleção, os arquivos serão processados e as análises estarão disponíveis.")
    st.write("**Importante:** Os arquivos não ficam salvos no sistema, eles são processados e descartados após a análise. A cada sessão, um novo upload é necessário para acessar as análises.")
    with st.form("upload_form"):
        st.write("Insira seu nome completo:")
        nome = st.text_input("Nome")
        submitted = st.form_submit_button("Confirmar")
        if submitted and nome.strip():
            st.session_state['nome'] = nome
            st.success(f"Olá, {nome}! Agora você pode fazer o upload do arquivo para acessar as análises.")

@st.dialog("Status do upload", icon='✅', width='small')
def sucess():
    st.success("🎉 Arquivo carregado com sucesso! As análises já estão disponíveis nas suas respectivas páginas.")
    if st.button("OK"):
        st.session_state['upload_concluido'] = True
        st.rerun()

# Abre o dialog apenas se o nome ainda não foi preenchido
if 'nome' not in st.session_state:
    show_instructions()
else:
    arquivo = st.file_uploader("Faça o upload do arquivo Excel", type=["xlsx"])
    
    if arquivo is not None:
        with st.spinner("Processando..."):
            arquivo_df = pd.read_excel(arquivo)
            notas, info_turma = processar_arquivo(
                arquivo_df,
                arquivo
            )
            st.session_state['notas'] = notas
            st.session_state['info_turma'] = info_turma
        sucess()