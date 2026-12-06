import datetime
import os
from io import BytesIO

import pandas as pd
import streamlit as st
from PyPDF2 import PdfMerger

from utils import marcacoes
from utils.analise_componentes import (
    bloco_turma,
    mostrar_comparativo_turmas,
    processar_upload,
    tratar_clique_aluno,
)
from utils.analise_dados import (
    ETAPA_DO_TIPO,
    ROTULO_CURTO,
    TIPOS,
    TIPOS_BIMESTRES,
    comparativo_turmas,
    info_valor,
    montar_historico,
    percentuais_periodo,
    tabela_equivalencias,
    unificar_disciplinas,
    validar_anos,
    validar_turmas,
    validar_vigente,
)
from utils.componentes import (
    gerar_pdf_conselho,
    mostrar_lista_conselho,
    mostrar_panorama_turma,
)

st.set_page_config(layout="wide")

# Uma vez por execução: permite à loja de marcações saber se os multiselects
# da análise foram desenhados na execução anterior
marcacoes.nova_execucao()

CONSELHO = "Conselho de classe"
ANALISE = "Análise de desempenho"

VIGENTE = "Ano vigente"
ANOS = "Ao longo dos anos"
TURMAS = "Entre turmas do mesmo ano"

# Máximo de planilhas na análise ao longo dos anos
MAX_ANOS = 4

# Um bloco de upload por bimestre (conselho e análise do ano vigente)
BIMESTRES = [
    {"etapa": ETAPA_DO_TIPO[tipo], "tipo": tipo}
    for tipo in TIPOS_BIMESTRES
]


# =============================================================================
# UTILITÁRIOS
# =============================================================================

def lembrar(chave, padrao=None):
    """
    O Streamlit descarta o valor de um widget quando ele não é desenhado.
    Alguns campos só aparecem em uma das visões, então o valor é copiado
    para uma chave própria (guardar) e restaurado quando o campo volta.
    Chamar ANTES de desenhar o widget.
    """
    if chave in st.session_state:
        return

    espelho = f"_lembrado_{chave}"

    if espelho in st.session_state:
        st.session_state[chave] = st.session_state[espelho]
    elif padrao is not None:
        st.session_state[chave] = padrao


def guardar(chave):
    """Chamar DEPOIS de desenhar o widget (ver lembrar)."""
    st.session_state[f"_lembrado_{chave}"] = st.session_state[chave]


def identidade(item):
    """Curso + turma + período letivo: o que identifica uma turma."""
    return tuple(
        info_valor(item["info"], campo)
        for campo in ("Nível", "Turma:", "Período Letivo:")
    )


def agrupar_por_turma(itens):
    """
    Agrupa os arquivos da mesma turma (um por bimestre, na ordem dos
    bimestres). Retorna uma lista de (identidade, itens, extras), onde
    extras são arquivos repetidos do mesmo bimestre (ignorados).
    """
    grupos = {}

    for item in itens:
        grupos.setdefault(identidade(item), []).append(item)

    resultado = []

    for ident, do_grupo in grupos.items():
        por_bimestre = {}
        extras = []

        for item in do_grupo:
            if item["tipo"] in por_bimestre:
                extras.append(item["arquivo"])
            else:
                por_bimestre[item["tipo"]] = item

        resultado.append((ident, list(por_bimestre.values()), extras))

    return resultado


def historico_do_grupo(itens):
    """Histórico de uma turma ao longo dos bimestres enviados."""
    rotulos = [ROTULO_CURTO[ETAPA_DO_TIPO[i["tipo"]]] for i in itens]
    historico = montar_historico(
        [(r, i["tipo"], i["notas"]) for r, i in zip(rotulos, itens)]
    )

    return historico, rotulos


# =============================================================================
# VISUALIZAÇÃO
# =============================================================================

visao = st.radio(
    "Visualização",
    [CONSELHO, ANALISE],
    horizontal=True,
    key="visao",
    label_visibility="collapsed",
)

st.header(visao, divider="blue")

# =============================================================================
# CAMPOS DE CADA VISÃO
# =============================================================================

tipo_analise = VIGENTE
tipo_etapa = None
data = None
responsavel = ""

a, b, _, _ = st.columns(4)

if visao == CONSELHO:
    with a:
        lembrar("data_conselho")
        data = st.date_input(
            "Data",
            value="today",
            max_value="today",
            format="DD/MM/YYYY",
            key="data_conselho",
        )
        guardar("data_conselho")

    with b:
        lembrar("responsavel_conselho")
        responsavel = st.text_input(
            "Responsável", key="responsavel_conselho"
        )
        guardar("responsavel_conselho")

else:
    with a:
        lembrar("tipo_analise")
        tipo_analise = st.selectbox(
            "**Tipo de análise**",
            [VIGENTE, ANOS, TURMAS],
            key="tipo_analise",
        )
        guardar("tipo_analise")

    with b:
        if tipo_analise != VIGENTE:
            lembrar("tipo_etapa", padrao=TIPOS[-1])
            tipo_etapa = st.selectbox(
                "**Etapa a analisar**",
                TIPOS,
                help=(
                    "Todas as planilhas enviadas devem corresponder "
                    "a esta etapa."
                ),
                key="tipo_etapa",
            )
            guardar("tipo_etapa")

# =============================================================================
# UPLOAD DOS ARQUIVOS (comum às duas visões)
#
#   - conselho e análise do ano vigente: um bloco por bimestre, cada um
#     liberado só depois que o anterior tiver pelo menos um arquivo;
#   - análise ao longo dos anos / entre turmas: um único campo, para a
#     etapa escolhida.
#
# Os campos têm as mesmas chaves nas duas visões; por isso os arquivos
# continuam enviados quando o usuário alterna entre elas.
# =============================================================================

modo_bimestres = (visao == CONSELHO) or (tipo_analise == VIGENTE)

arquivos_por_bimestre = []
arquivos_livres = []
ignorados = []

if modo_bimestres:
    st.markdown("**Faça o upload dos arquivos Excel**")
    st.caption(
        "Cada bimestre só é liberado depois que o bimestre anterior tiver "
        "pelo menos um arquivo."
    )

    colunas_upload = st.columns(4)

    for i, bim in enumerate(BIMESTRES):
        liberado = (i == 0) or len(arquivos_por_bimestre[i - 1]) > 0

        with colunas_upload[i]:
            arquivos = st.file_uploader(
                f"**{bim['tipo']}**",
                type=["xls"],
                accept_multiple_files=True,
                disabled=not liberado,
                key=f"upload_bimestre_{i + 1}",
            )

            if not liberado:
                st.caption(
                    f"🔒 Envie ao menos um arquivo do "
                    f"{BIMESTRES[i - 1]['etapa']} para liberar."
                )

                # Arquivo que ficou no campo depois que o bimestre
                # anterior foi esvaziado: não entra na análise
                if arquivos:
                    ignorados.append(bim["etapa"])

                arquivos = []

        arquivos_por_bimestre.append(arquivos)

else:
    enviados = st.file_uploader(
        "**Faça o upload dos arquivos Excel**",
        type=["xlsx", "xls"],
        accept_multiple_files=True,
        key=f"upload_{tipo_analise}",
    )

    arquivos_livres = [(tipo_etapa, arq) for arq in (enviados or [])]

# =============================================================================
# UPLOAD DAS FOTOS (comum às duas visões)
# =============================================================================

col_fotos, _ = st.columns([1, 2])

with col_fotos:
    fotos_alunos = st.file_uploader(
        "**Faça o upload de uma pasta com as fotos dos alunos (opcional)**",
        accept_multiple_files="directory",
        type=["jpg", "png"],
        help="As imagens devem estar dentro de uma única pasta. "
             "Tipos de arquivo aceitos: .jpg e .png",
        key="uploader_fotos"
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


# =============================================================================
# CARREGAMENTO E VALIDAÇÃO
# =============================================================================

def carregar_bimestres(por_bimestre):
    """
    Lê e processa as planilhas dos blocos de bimestre (com cache por
    arquivo). Retorna uma lista de dicts
    {"file_id", "arquivo", "tipo", "etapa_esperada", "info", "notas"}
    na ordem dos bimestres, ou None se algum arquivo falhar.
    """
    if not any(por_bimestre):
        return []

    itens = []

    with st.spinner("Processando..."):
        for bim, arquivos in zip(BIMESTRES, por_bimestre):
            for arq in arquivos:
                try:
                    notas, info = processar_upload(arq)
                except Exception as erro:
                    st.error(
                        f"Não foi possível processar **{arq.name}**: {erro}"
                    )
                    return None

                itens.append({
                    "file_id": arq.file_id,
                    "arquivo": arq.name,
                    "tipo": bim["tipo"],
                    "etapa_esperada": bim["etapa"],
                    "info": info,
                    "notas": notas,
                })

    return itens


def carregar_itens(lista):
    """
    Lê e processa as planilhas. Recebe [(tipo, arquivo), ...] e retorna
    uma lista de dicts {"file_id", "arquivo", "tipo", "info", "notas"}
    ou None se algum arquivo falhar.
    """
    itens = []

    with st.spinner("Processando..."):
        for tipo, arq in lista:
            try:
                notas, info = processar_upload(arq)
            except Exception as erro:
                st.error(
                    f"Não foi possível processar **{arq.name}**: {erro}"
                )
                return None

            itens.append({
                "file_id": arq.file_id,
                "arquivo": arq.name,
                "tipo": tipo,
                "info": info,
                "notas": notas,
            })

    return itens


def etapas_invalidas(itens):
    """
    Confere se cada arquivo é do bimestre do bloco em que foi enviado.
    Mostra os erros e retorna True se houver algum.
    """
    invalidos = [
        i for i in itens
        if info_valor(i["info"], "Etapa:") != i["etapa_esperada"]
    ]

    if not invalidos:
        return False

    st.error(
        "Há arquivos enviados no bloco de bimestre errado. "
        "Corrija ou remova esses arquivos para continuar."
    )

    for i in invalidos:
        st.warning(
            f"**{i['arquivo']}** foi enviado no bloco do "
            f"**{i['etapa_esperada']}**, mas corresponde à etapa "
            f"**{info_valor(i['info'], 'Etapa:')}**."
        )

    return True


def mostrar_mensagens(erros, avisos):
    """Exibe erros e avisos. Retorna True se a análise pode continuar."""
    for erro in erros:
        st.error(erro)

    for aviso in avisos:
        st.warning(aviso)

    return not erros


def mostrar_equivalencias(itens, rotulos):
    """
    Quadro de conferência dos nomes de disciplina agrupados.
    Só aparece quando algum nome realmente variou entre os arquivos.
    """
    quadro = tabela_equivalencias(itens, rotulos)

    variou = quadro.apply(
        lambda linha: len({v for v in linha if v != "—"}) > 1,
        axis=1
    ).any()

    if not variou:
        return

    with st.expander("Disciplinas agrupadas entre os arquivos"):
        st.caption(
            "A mesma disciplina muda de nome conforme a série e o ano "
            "(numeração, carga horária, grafia). Abaixo, o nome original "
            "em cada arquivo e a disciplina em que foram agrupados."
        )
        st.dataframe(quadro)


def escolher_periodo(rotulos, chave):
    """Seletor do período exibido no panorama e no quadro geral."""
    if len(rotulos) == 1:
        return 0

    # Incluir a quantidade na chave faz o padrão voltar ao período mais
    # recente sempre que uma planilha nova é adicionada
    escolhido = st.radio(
        "**Período em análise** (panorama e quadro geral)",
        rotulos,
        index=len(rotulos) - 1,
        horizontal=True,
        key=f"{chave}_{len(rotulos)}",
    )

    return rotulos.index(escolhido)


# =============================================================================
# VISÃO: CONSELHO DE CLASSE
# =============================================================================

def pdf_do_conselho(local, dados_conselho_pdf):
    """
    Botões para gerar e baixar o PDF do conselho, desenhados em `local`
    (um st.container reservado logo após o panorama). O PDF reúne todas as
    turmas enviadas.
    """
    with local:
        col_gerar, col_baixar, _ = st.columns([1, 1, 2])

        with col_gerar:
            gerar = st.button("📄 Gerar PDF do Conselho", key="gerar")

        if len(dados_conselho_pdf) > 1:
            st.caption(
                f"O PDF reúne os {len(dados_conselho_pdf)} arquivos enviados."
            )

        if gerar:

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
                        relatos=turma["relatos"]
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

        # O download é desenhado depois da geração, para já aparecer
        # com o PDF novo
        with col_baixar:
            if st.session_state.get("pdf_conselho_bytes"):

                st.download_button(
                    label="📥 Baixar PDF do Conselho",
                    data=st.session_state["pdf_conselho_bytes"],
                    file_name=st.session_state["pdf_conselho_nome"],
                    mime="application/pdf",
                    key="baixar_pdf_conselho",
                    on_click="ignore"
                )


def visao_conselho(turmas):
    # Arquivos da mesma turma, para o histórico do modal do aluno
    grupos = {
        ident: itens for ident, itens, _ in agrupar_por_turma(turmas)
    }

    dados_conselho_pdf = []
    local_pdf = None

    for t in turmas:
        file_id = t["file_id"]
        notas = t["notas"]
        info_turma = t["info"]
        tipo = t["tipo"]

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.markdown(
                f"**Curso**<br>{info_valor(info_turma, 'Nível')}",
                unsafe_allow_html=True
            )

        with col2:
            st.markdown(
                f"**Turma**<br>{info_valor(info_turma, 'Turma:')}",
                unsafe_allow_html=True
            )

        with col3:
            st.markdown(
                f"**Etapa**<br>{info_valor(info_turma, 'Etapa:')}",
                unsafe_allow_html=True
            )

        with col4:
            st.markdown(
                f"**Período letivo**<br>"
                f"{info_valor(info_turma, 'Período Letivo:')}",
                unsafe_allow_html=True
            )

        # NAAPI / vulneráveis são caixas de seleção na tabela de detalhes.
        # O estado fica na loja de marcações (compartilhada com a análise)
        # e é lido ANTES do panorama, para "Alerta" virar "Atenção
        # imediata" na mesma execução em que a caixa é marcada.
        marcado = marcacoes.sincronizar_conselho(file_id)
        naapi = marcado["naapi"]
        vulneraveis = marcado["vulneraveis"]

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

        # Lugar dos botões do PDF: logo após o (primeiro) panorama. Fica
        # reservado agora e é preenchido no fim da função, quando os dados
        # de todas as turmas já existem.
        if local_pdf is None:
            local_pdf = st.container()

        # O panorama só grava o clique em st.session_state[chave_clique];
        # quem abre o modal é esta chamada.
        historico, rotulos = historico_do_grupo(grupos[identidade(t)])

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

        # =========================================================
        # LISTA PARA O CONSELHO
        # =========================================================

        mostrar_lista_conselho(
            notas,
            alunos_classificados,
            naapi=naapi,
            vulneraveis=vulneraveis,
            fotos=st.session_state.get("fotos_dict", {}),
            tipo=tipo,
            key=marcacoes.chave_conselho(file_id),
            valores_iniciais=marcado,
        )

        dados_conselho_pdf.append({
            "notas": notas,
            "info_turma": info_turma,
            "tipo": tipo,
            "alunos_classificados": alunos_classificados,
            "naapi": naapi,
            "vulneraveis": vulneraveis,
            # Os relatos vêm da loja: valem mesmo que a tabela tenha sido
            # recriada (por exemplo, ao voltar da análise)
            "relatos": marcado["relatos"],
        })

        st.divider()

    # O PDF é gerado aqui, com os dados de todas as turmas, mas os botões
    # aparecem no lugar reservado logo após o panorama
    pdf_do_conselho(local_pdf, dados_conselho_pdf)


# =============================================================================
# VISÃO: ANÁLISE DE DESEMPENHO
# =============================================================================

def analisar_turma_vigente(itens, n):
    """Evolução de uma turma ao longo dos bimestres enviados."""
    erros, avisos = validar_vigente(itens)

    if not mostrar_mensagens(erros, avisos):
        return

    historico, rotulos = historico_do_grupo(itens)
    rotulos_longos = [ETAPA_DO_TIPO[i["tipo"]] for i in itens]

    escolhido = escolher_periodo(rotulos_longos, f"periodo_vigente_{n}")
    item = itens[escolhido]

    bloco_turma(
        chave=f"vigente_{item['file_id']}",
        id_arquivo=item["file_id"],
        notas=item["notas"],
        info_turma=item["info"],
        tipo=item["tipo"],
        modo="evolucao",
        historico=historico,
        rotulos=rotulos,
    )


def analisar_vigente(turmas):
    # Com várias turmas enviadas, cada uma tem a sua análise
    grupos = agrupar_por_turma(turmas)

    for n, (ident, itens, _) in enumerate(grupos):
        if len(grupos) > 1:
            curso, turma, periodo = ident
            st.subheader(f"Turma {turma} · {curso} · {periodo}")

        analisar_turma_vigente(itens, n)

        if len(grupos) > 1:
            st.divider()


def analisar_anos(arquivos):
    if not arquivos:
        st.info(
            f"Envie as planilhas de até {MAX_ANOS} anos para comparar a "
            f"evolução dos alunos."
        )
        return

    if len(arquivos) > MAX_ANOS:
        st.error(
            f"Envie no máximo {MAX_ANOS} planilhas "
            f"(foram enviadas {len(arquivos)})."
        )
        return

    itens = carregar_itens(arquivos)

    if itens is None:
        return

    # Ordem cronológica pelo período letivo. Vem antes de unificar os
    # nomes porque o período mais recente define o nome exibido.
    itens.sort(key=lambda i: info_valor(i["info"], "Período Letivo:"))
    rotulos = [info_valor(i["info"], "Período Letivo:") for i in itens]

    # Os nomes das disciplinas mudam de uma série para outra
    originais = itens
    itens, avisos_nomes = unificar_disciplinas(originais)

    erros, avisos = validar_anos(itens, tipo_etapa)

    if not mostrar_mensagens(erros, avisos + avisos_nomes):
        return

    mostrar_equivalencias(originais, rotulos)

    if len(itens) == 1:
        st.info(
            "Envie ao menos duas planilhas para ver a evolução "
            "ao longo dos anos."
        )

    historico = montar_historico(
        [(r, tipo_etapa, i["notas"]) for r, i in zip(rotulos, itens)]
    )

    escolhido = escolher_periodo(rotulos, "periodo_anos")
    item = itens[escolhido]

    bloco_turma(
        chave=f"anos_{item['file_id']}",
        id_arquivo=item["file_id"],
        notas=item["notas"],
        info_turma=item["info"],
        tipo=tipo_etapa,
        modo="evolucao",
        historico=historico,
        rotulos=rotulos,
    )


def analisar_turmas(arquivos):
    if not arquivos:
        st.info("Envie as planilhas de duas ou mais turmas para comparar.")
        return

    itens = carregar_itens(arquivos)

    if itens is None:
        return

    erros, avisos = validar_turmas(itens, tipo_etapa)

    if not mostrar_mensagens(erros, avisos):
        return

    # Turmas de séries diferentes também nomeiam as disciplinas de
    # forma diferente (MATEMÁTICA 1, MATEMÁTICA 2...)
    originais = itens
    itens, avisos_nomes = unificar_disciplinas(originais)

    for aviso in avisos_nomes:
        st.warning(aviso)

    mostrar_equivalencias(
        originais,
        [info_valor(i["info"], "Turma:") for i in itens]
    )

    if len(itens) == 1:
        st.info("Envie ao menos duas turmas para ver o comparativo.")

    percentuais = {
        info_valor(i["info"], "Turma:"): percentuais_periodo(
            i["notas"], tipo_etapa
        )
        for i in itens
    }

    if len(itens) > 1:
        medias, abaixo = comparativo_turmas(percentuais)
        mostrar_comparativo_turmas(medias, abaixo)
        st.divider()

    # Média de cada disciplina considerando todas as turmas juntas
    todas = (
        pd.concat(percentuais.values(), ignore_index=True)
        .groupby("Disciplina")["Percentual"]
        .mean()
    )

    for item in itens:
        bloco_turma(
            chave=f"turmas_{item['file_id']}",
            id_arquivo=item["file_id"],
            notas=item["notas"],
            info_turma=item["info"],
            tipo=tipo_etapa,
            modo="comparacao",
            medias_todas=todas,
        )

        st.divider()


# =============================================================================
# EXECUÇÃO
# =============================================================================

if modo_bimestres:
    if ignorados:
        st.warning(
            "Ignorado(s) por falta do bimestre anterior: "
            f"**{', '.join(ignorados)}**. "
            "Envie as planilhas em ordem, sem pular bimestres."
        )

    turmas = carregar_bimestres(arquivos_por_bimestre)

    if turmas is None or etapas_invalidas(turmas):
        pass

    elif not turmas:
        st.info("Envie a planilha do 1º bimestre para iniciar.")

    else:
        # Dois arquivos da mesma turma no mesmo bimestre: só o primeiro
        # entra no histórico de evolução
        for ident, _, extras in agrupar_por_turma(turmas):
            if extras:
                st.warning(
                    f"Mais de um arquivo da turma **{ident[1]}** no mesmo "
                    f"bimestre ({', '.join(extras)}). No histórico de "
                    f"evolução vale o primeiro enviado."
                )

        if visao == CONSELHO:
            visao_conselho(turmas)
        else:
            analisar_vigente(turmas)

elif tipo_analise == ANOS:
    analisar_anos(arquivos_livres)

else:
    analisar_turmas(arquivos_livres)