import streamlit as st
import pandas as pd
import os
from utils.processando_notas import processar_arquivo
from utils.componentes import *
import datetime

st.set_page_config(layout="wide")
st.header("Conselho de classe", divider='blue')

w, x, y, z = st.columns(4)

with w:
    data = st.date_input("Data", value='today', max_value='today', format='DD/MM/YYYY')

with x:
    responsavel = st.text_input("Responsável")

a, b, c = st.columns(3)
with a:
    tipos = ['1º bimestre - Máximo 20 pontos','2º bimestre - Máximo 30 pontos','3º bimestre - Máximo 20 pontos','4º bimestre - Máximo 30 pontos', 'Semestral: 1º + 2º - Máximo 50 pontos', 'Anual: 1º + 2º + 3º + 4º - Máximo 100 pontos']
    tipo = st.selectbox("**Tipo do conselho**", tipos)
with b:
    arquivo = st.file_uploader("**Faça o upload do arquivo Excel**", type=["xls"], accept_multiple_files=True)
    notas_processadas = {}    
    turmas_processadas = {}
    if arquivo is not None:
        with st.spinner("Processando..."):
            for a in arquivo:
                arquivo_df = pd.read_excel(a)
                notas, info_turma = processar_arquivo(
                    arquivo_df,
                    a
                )
                notas_processadas[a.file_id] = notas
                turmas_processadas[a.file_id] = info_turma
                # st.session_state['notas'] = notas
                # st.session_state['info_turma'] = info_turma
with c:
    fotos_alunos = st.file_uploader(
        "**Faça o upload de uma pasta com as fotos dos alunos (opcional)**",
        accept_multiple_files="directory",
        type=["jpg", "png"],
        help="As imagens devem estar dentro de uma única pasta. "
             "Tipos de arquivo aceitos: .jpg e .png",
        key="uploader_fotos_conselho"
    )

    if st.button(
        "Confirmar upload das fotos",
        key="confirmar_upload_fotos"
    ):
        if fotos_alunos:
            st.session_state["fotos_dict"] = {
                os.path.basename(
                    foto.name.replace("\\", "/")
                ): foto
                for foto in fotos_alunos
            }

            st.session_state["upload_fotos"] = True

            st.toast(
                f"🎉 {len(fotos_alunos)} fotos carregadas com sucesso!",
                duration="long"
            )

        else:
            st.warning("Selecione uma pasta com fotos antes de confirmar.")

    # Mostra o estado atual sem repetir a mensagem de sucesso
    if st.session_state.get("upload_fotos", False):
        quantidade = len(
            st.session_state.get("fotos_dict", {})
        )

        st.caption(
            f"✅ {quantidade} fotos carregadas."
        )

st.divider()

etapas_esperadas = {
    '1º bimestre - Máximo 20 pontos': '1º Bimestre',
    '2º bimestre - Máximo 30 pontos': '2º Bimestre',
    '3º bimestre - Máximo 20 pontos': '3º Bimestre',
    '4º bimestre - Máximo 30 pontos': '4º Bimestre',
    'Semestral: 1º + 2º - Máximo 50 pontos': '1º + 2º Bimestre',
    'Anual: 1º + 2º + 3º + 4º - Máximo 100 pontos': 'Nota Final'
}

etapa_esperada = etapas_esperadas[tipo]

arquivos_invalidos = []

for arq in arquivo:
    etapa_arquivo = turmas_processadas[arq.file_id]['Etapa:'][0]

    if etapa_arquivo != etapa_esperada:
        arquivos_invalidos.append(
            (arq.name, etapa_arquivo)
        )

if arquivos_invalidos:
    st.error(
        f"Os arquivos enviados devem corresponder à etapa "
        f"**{etapa_esperada}**."
    )

    for nome, etapa in arquivos_invalidos:
        st.warning(
            f"**{nome}** corresponde à etapa **{etapa}**."
        )

else:
    if (arquivo is not None) and len(notas_processadas) > 0:
        dados_conselho_pdf = []
        for arq in arquivo:
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.markdown(
                    f"**Curso**<br>"
                    f"{turmas_processadas[arq.file_id]['Nível'][0]}",
                    unsafe_allow_html=True
                )

            with col2:
                st.markdown(
                    f"**Turma**<br>"
                    f"{turmas_processadas[arq.file_id]['Turma:'][0]}",
                    unsafe_allow_html=True
                )

            with col3:
                st.markdown(
                    f"**Etapa**<br>"
                    f"{turmas_processadas[arq.file_id]['Etapa:'][0]}",
                    unsafe_allow_html=True
                )

            with col4:
                st.markdown(
                    f"**Período letivo**<br>"
                    f"{turmas_processadas[arq.file_id]['Período Letivo:'][0]}",
                    unsafe_allow_html=True
                )

            col5, col6 = st.columns(2)
            key_naapi = f"naapi_{arq.file_id}"
            key_vulneraveis = f"vulneraveis_{arq.file_id}"

            with col5:
                st.multiselect(
                    "Alunos assistidos pelo NAAPI:",
                    notas_processadas[arq.file_id]['Nome do Aluno'].unique(),
                    key=key_naapi
                )

            with col6:
                st.multiselect(
                    "Alunos vulneráveis:",
                    notas_processadas[arq.file_id]['Nome do Aluno'].unique(),
                    key=key_vulneraveis
                )

            naapi = st.session_state.get(key_naapi, [])
            vulneraveis = st.session_state.get(key_vulneraveis, [])
            #mostrar_panorama_turma(notas_processadas[arq.file_id], tipo, alunos_naapi=naapi, alunos_vulneraveis=vulneraveis)

            st.divider()

            # =========================================================
            # PANORAMA
            # =========================================================

            alunos_classificados = mostrar_panorama_turma(
                notas_processadas[arq.file_id],
                tipo,
                alunos_naapi=naapi,
                alunos_vulneraveis=vulneraveis
            )

            dados_conselho_pdf.append({
                "file_id": arq.file_id,
                "notas": notas_processadas[arq.file_id],
                "info_turma": turmas_processadas[arq.file_id],
                "alunos_classificados": alunos_classificados,
                "naapi": key_naapi,
                "vulneraveis": key_vulneraveis
            })


            # =========================================================
            # LISTA PARA O CONSELHO
            # =========================================================

            relatos = mostrar_lista_conselho(
                notas_processadas[arq.file_id],
                alunos_classificados,
                naapi=naapi,
                vulneraveis=vulneraveis,
                fotos=st.session_state.get("fotos_dict", {}),
                tipo=tipo,
                key=f"relatos_{arq.file_id}"
            )

            dados_conselho_pdf[-1]["relatos"] = relatos

            st.divider()     

            
        # =========================================================
        # GERAÇÃO DO PDF
        # =========================================================

        if st.button("📄 Gerar PDF do Conselho", key="gerar"):

            with st.spinner("Gerando PDF..."):

                merger = PdfMerger()

                for turma in dados_conselho_pdf:

                    pdf_bytes = gerar_pdf_conselho(
                        notas=turma["notas"],
                        alunos_classificados=turma["alunos_classificados"],
                        info_turma=turma["info_turma"],
                        naapi=st.session_state.get(turma["naapi"], []),
                        vulneraveis=st.session_state.get(turma["vulneraveis"], []),
                        tipo=tipo,
                        data=data,
                        responsavel=responsavel,
                        fotos=st.session_state.get("fotos_dict", {}),
                        relatos=turma.get("relatos", {})
                    )

                    merger.append(BytesIO(pdf_bytes))

                pdf_final = BytesIO()
                merger.write(pdf_final)
                merger.close()

                pdf_final.seek(0)

                # Armazena o PDF na sessão
                st.session_state["pdf_conselho_bytes"] = pdf_final.getvalue()

                st.session_state["pdf_conselho_nome"] = (
                    f"conselho_{datetime.datetime.now():%Y-%m-%d_%H-%M}.pdf"
                )

            st.success("PDF gerado com sucesso!")


        # =========================================================
        # DOWNLOAD DO PDF
        # =========================================================

        if st.session_state.get("pdf_conselho_bytes"):

            st.download_button(
                label="📥 Baixar PDF do Conselho",
                data=st.session_state["pdf_conselho_bytes"],
                file_name=st.session_state["pdf_conselho_nome"],
                mime="application/pdf",
                key="baixar_pdf_conselho",
                on_click="ignore"
            )
