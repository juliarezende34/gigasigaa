import streamlit as st
import pandas as pd
import os
from utils.processando_notas import processar_arquivo
from utils.componentes import *
import datetime

st.set_page_config(layout="wide")
st.header("Conselho de classe", divider='blue')

# =========================================================
# CONFIGURAÇÃO DOS BIMESTRES
# =========================================================
# Cada bloco de upload corresponde a um bimestre.
# "tipo" mantém o mesmo texto que antes vinha do selectbox, pois é o
# valor que as funções de utils/componentes esperam receber.
# "etapa" é o texto que deve aparecer no campo 'Etapa:' do arquivo.
BIMESTRES = [
    {"etapa": "1º Bimestre", "tipo": "1º bimestre - Máximo 20 pontos"},
    {"etapa": "2º Bimestre", "tipo": "2º bimestre - Máximo 30 pontos"},
    {"etapa": "3º Bimestre", "tipo": "3º bimestre - Máximo 20 pontos"},
    {"etapa": "4º Bimestre", "tipo": "4º bimestre - Máximo 30 pontos"},
]

w, x, y, z = st.columns(4)

with w:
    data = st.date_input("Data", value='today', max_value='today', format='DD/MM/YYYY')

with x:
    responsavel = st.text_input("Responsável")

# =========================================================
# UPLOAD DAS NOTAS (UM BLOCO POR BIMESTRE)
# =========================================================

st.markdown("**Faça o upload dos arquivos Excel**")
st.caption(
    "Cada bimestre só é liberado depois que o bimestre anterior tiver "
    "pelo menos um arquivo."
)

colunas_upload = st.columns(4)
arquivos_por_bimestre = []

for i, bim in enumerate(BIMESTRES):
    # O 1º bimestre está sempre liberado; os demais dependem do anterior.
    # Como o Streamlit executa de cima para baixo, o valor do uploader
    # anterior já está disponível aqui.
    liberado = (i == 0) or len(arquivos_por_bimestre[i - 1]) > 0

    with colunas_upload[i]:
        arquivos = st.file_uploader(
            f"**{bim['tipo']}**",
            type=["xls"],
            accept_multiple_files=True,
            disabled=not liberado,
            key=f"uploader_bimestre_{i + 1}"
        )

        if not liberado:
            st.caption(
                f"🔒 Envie ao menos um arquivo do "
                f"{BIMESTRES[i - 1]['etapa']} para liberar."
            )
            # Se o bloco anterior foi esvaziado depois, ignora o que
            # ficou neste bloco (os arquivos voltam a valer se o bloco
            # anterior receber arquivos de novo).
            arquivos = []

    arquivos_por_bimestre.append(arquivos)

# =========================================================
# UPLOAD DAS FOTOS
# =========================================================

col_fotos, _ = st.columns([1, 2])

with col_fotos:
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

# =========================================================
# PROCESSAMENTO DOS ARQUIVOS
# =========================================================
# Lista ordenada por bimestre. Cada item guarda o arquivo, o bimestre
# do bloco em que foi enviado e o resultado do processamento.

turmas = []

if any(arquivos_por_bimestre):
    with st.spinner("Processando..."):
        for bim, arquivos in zip(BIMESTRES, arquivos_por_bimestre):
            for arq in arquivos:
                arquivo_df = pd.read_excel(arq)
                notas, info_turma = processar_arquivo(
                    arquivo_df,
                    arq
                )
                turmas.append({
                    "arq": arq,
                    "file_id": arq.file_id,
                    "etapa_esperada": bim["etapa"],
                    "tipo": bim["tipo"],
                    "notas": notas,
                    "info_turma": info_turma,
                })

# =========================================================
# VALIDAÇÃO: O ARQUIVO PERTENCE AO BIMESTRE DO BLOCO?
# =========================================================

arquivos_invalidos = [
    t for t in turmas
    if t["info_turma"]['Etapa:'][0] != t["etapa_esperada"]
]

if arquivos_invalidos:
    st.error(
        "Há arquivos enviados no bloco de bimestre errado. "
        "Corrija ou remova esses arquivos para continuar."
    )

    for t in arquivos_invalidos:
        st.warning(
            f"**{t['arq'].name}** foi enviado no bloco do "
            f"**{t['etapa_esperada']}**, mas corresponde à etapa "
            f"**{t['info_turma']['Etapa:'][0]}**."
        )

elif len(turmas) > 0:
    dados_conselho_pdf = []

    for t in turmas:
        file_id = t["file_id"]
        notas = t["notas"]
        info_turma = t["info_turma"]
        tipo = t["tipo"]

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.markdown(
                f"**Curso**<br>"
                f"{info_turma['Nível'][0]}",
                unsafe_allow_html=True
            )

        with col2:
            st.markdown(
                f"**Turma**<br>"
                f"{info_turma['Turma:'][0]}",
                unsafe_allow_html=True
            )

        with col3:
            st.markdown(
                f"**Etapa**<br>"
                f"{info_turma['Etapa:'][0]}",
                unsafe_allow_html=True
            )

        with col4:
            st.markdown(
                f"**Período letivo**<br>"
                f"{info_turma['Período Letivo:'][0]}",
                unsafe_allow_html=True
            )

        col5, col6 = st.columns(2)
        key_naapi = f"naapi_{file_id}"
        key_vulneraveis = f"vulneraveis_{file_id}"

        with col5:
            st.multiselect(
                "Alunos assistidos pelo NAAPI:",
                notas['Nome do Aluno'].unique(),
                key=key_naapi
            )

        with col6:
            st.multiselect(
                "Alunos vulneráveis:",
                notas['Nome do Aluno'].unique(),
                key=key_vulneraveis
            )

        naapi = st.session_state.get(key_naapi, [])
        vulneraveis = st.session_state.get(key_vulneraveis, [])

        st.divider()

        # =========================================================
        # PANORAMA
        # =========================================================

        alunos_classificados = mostrar_panorama_turma(
            notas,
            tipo,
            alunos_naapi=naapi,
            alunos_vulneraveis=vulneraveis
        )

        dados_conselho_pdf.append({
            "file_id": file_id,
            "notas": notas,
            "info_turma": info_turma,
            "tipo": tipo,
            "alunos_classificados": alunos_classificados,
            "naapi": key_naapi,
            "vulneraveis": key_vulneraveis
        })

        # =========================================================
        # LISTA PARA O CONSELHO
        # =========================================================

        relatos = mostrar_lista_conselho(
            notas,
            alunos_classificados,
            naapi=naapi,
            vulneraveis=vulneraveis,
            fotos=st.session_state.get("fotos_dict", {}),
            tipo=tipo,
            key=f"relatos_{file_id}"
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
                    tipo=turma["tipo"],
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