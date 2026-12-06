import streamlit as st
import pandas as pd
import os
from utils.processando_notas import processar_arquivo
from utils.componentes import *
from utils.analise_componentes import processar_upload, tratar_clique_aluno
from utils.analise_dados import (
    ETAPA_DO_TIPO,
    ROTULO_CURTO,
    info_valor,
    montar_historico,
)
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
                # Cada clique no panorama causa um rerun; o cache evita
                # reler e reprocessar o Excel a cada vez.
                notas, info_turma = processar_upload(arq)
                turmas.append({
                    "arq": arq,
                    "file_id": arq.file_id,
                    "etapa_esperada": bim["etapa"],
                    "tipo": bim["tipo"],
                    "notas": notas,
                    "info_turma": info_turma,
                })

def historico_da_turma(turma_atual, todas_as_turmas):
    """
    Reúne os arquivos da MESMA turma em todos os bimestres enviados e monta
    o histórico usado no modal de evolução do aluno.
    Retorna (historico, rotulos), como a página de análise de desempenho.
    """
    def identidade(t):
        # Mesmos campos que validar_vigente exige que coincidam
        return tuple(
            info_valor(t["info_turma"], campo)
            for campo in ("Nível", "Turma:", "Período Letivo:")
        )

    alvo = identidade(turma_atual)

    # Um arquivo por bimestre (a lista já vem na ordem dos bimestres)
    por_bimestre = {}
    for t in todas_as_turmas:
        if identidade(t) == alvo:
            por_bimestre.setdefault(t["tipo"], t)

    da_turma = list(por_bimestre.values())

    rotulos = [ROTULO_CURTO[ETAPA_DO_TIPO[t["tipo"]]] for t in da_turma]
    historico = montar_historico(
        [(r, t["tipo"], t["notas"]) for r, t in zip(rotulos, da_turma)]
    )

    return historico, rotulos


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

        # NAAPI / vulneráveis agora são caixas de seleção na tabela de
        # detalhes da turma. O estado vem do componente da tabela e já está
        # em st.session_state no início da execução, então é lido ANTES do
        # panorama: assim "Alerta" vira "Atenção imediata" na mesma execução
        # em que a caixa é marcada.
        chave_conselho = f"conselho_{file_id}"

        estado = estado_conselho(chave_conselho)
        naapi = estado["naapi"]
        vulneraveis = estado["vulneraveis"]

        st.caption(
            "Marque NAAPI / Vulnerável nas caixas da coluna correspondente "
            "da tabela de detalhes, mais abaixo."
        )

        st.divider()

        # =========================================================
        # PANORAMA
        # =========================================================

        chave_clique = f"clique_{file_id}"

        alunos_classificados = mostrar_panorama_turma(
            notas,
            tipo,
            alunos_naapi=naapi,
            alunos_vulneraveis=vulneraveis,
            chave_clique=chave_clique
        )

        # O panorama só grava o clique em st.session_state[chave_clique];
        # quem abre o modal é esta chamada.
        historico, rotulos = historico_da_turma(t, turmas)

        tratar_clique_aluno(
            chave_clique=chave_clique,
            alunos=alunos_classificados,
            notas=notas,
            info_turma=info_turma,
            tipo=tipo,
            naapi=naapi,
            vulneraveis=vulneraveis,
            modo="evolucao",
            historico=historico,
            rotulos=rotulos,
        )

        dados_conselho_pdf.append({
            "file_id": file_id,
            "notas": notas,
            "info_turma": info_turma,
            "tipo": tipo,
            "alunos_classificados": alunos_classificados,
            "naapi": naapi,
            "vulneraveis": vulneraveis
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
            key=chave_conselho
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
                    naapi=turma["naapi"],
                    vulneraveis=turma["vulneraveis"],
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