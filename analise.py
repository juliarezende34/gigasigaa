import os

import pandas as pd
import streamlit as st

from utils.analise_componentes import (
    bloco_turma,
    mostrar_comparativo_turmas,
    processar_upload,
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

st.set_page_config(layout="wide")
st.header("Análise de desempenho", divider='blue')

VIGENTE = "Ano vigente"
ANOS = "Ao longo dos anos"
TURMAS = "Entre turmas do mesmo ano"

# Máximo de planilhas na análise ao longo dos anos
MAX_ANOS = 4

# =============================================================================
# CABEÇALHO E UPLOADS (mesmo layout da página do conselho)
# =============================================================================

a, b, c = st.columns(3)

with a:
    tipo_analise = st.selectbox(
        "**Tipo de análise**",
        [VIGENTE, ANOS, TURMAS]
    )

    tipo_etapa = None

    if tipo_analise != VIGENTE:
        tipo_etapa = st.selectbox(
            "**Etapa a analisar**",
            TIPOS,
            index=len(TIPOS) - 1,
            help="Todas as planilhas enviadas devem corresponder a esta etapa."
        )

with b:
    arquivos = []
    ignorados = []

    if tipo_analise == VIGENTE:
        # Um campo por bimestre; cada um só é liberado depois do anterior
        anterior_enviado = True

        for tipo_bimestre in TIPOS_BIMESTRES:
            etapa = ETAPA_DO_TIPO[tipo_bimestre]

            arq = st.file_uploader(
                f"**{etapa}** - planilha Excel",
                type=["xlsx", "xls"],
                key=f"upload_vigente_{etapa}",
                disabled=not anterior_enviado,
                help=(
                    None if anterior_enviado
                    else "Envie primeiro a planilha do bimestre anterior."
                ),
            )

            if arq is not None and not anterior_enviado:
                # Arquivo antigo que ficou no campo depois que o bimestre
                # anterior foi removido: não entra na análise
                ignorados.append(etapa)
            elif arq is not None:
                arquivos.append((tipo_bimestre, arq))

            anterior_enviado = anterior_enviado and arq is not None

    else:
        enviados = st.file_uploader(
            "**Faça o upload dos arquivos Excel**",
            type=["xlsx", "xls"],
            accept_multiple_files=True,
            key=f"upload_{tipo_analise}",
        )

        arquivos = [(tipo_etapa, arq) for arq in (enviados or [])]

with c:
    fotos_alunos = st.file_uploader(
        "**Faça o upload de uma pasta com as fotos dos alunos (opcional)**",
        accept_multiple_files="directory",
        type=["jpg", "png"],
        help="As imagens devem estar dentro de uma única pasta. "
             "Tipos de arquivo aceitos: .jpg e .png",
        key="uploader_fotos_analise"
    )

    if st.button(
        "Confirmar upload das fotos",
        key="confirmar_upload_fotos_analise"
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
# FUNÇÕES AUXILIARES
# =============================================================================

def carregar_itens(lista):
    """
    Lê e processa as planilhas. Retorna uma lista de dicts
    {"arquivo", "tipo", "info", "notas"} ou None se algum arquivo falhar.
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
# ANÁLISES
# =============================================================================

def analisar_vigente():
    if ignorados:
        st.warning(
            "Ignorado(s) por falta do bimestre anterior: "
            f"**{', '.join(ignorados)}**. "
            "Envie as planilhas em ordem, sem pular bimestres."
        )

    if not arquivos:
        st.info("Envie a planilha do 1º bimestre para iniciar a análise.")
        return

    itens = carregar_itens(arquivos)

    if itens is None:
        return

    erros, avisos = validar_vigente(itens)

    if not mostrar_mensagens(erros, avisos):
        return

    rotulos_longos = [ETAPA_DO_TIPO[i["tipo"]] for i in itens]
    rotulos = [ROTULO_CURTO[r] for r in rotulos_longos]

    historico = montar_historico(
        [(r, i["tipo"], i["notas"]) for r, i in zip(rotulos, itens)]
    )

    escolhido = escolher_periodo(rotulos_longos, "periodo_vigente")
    item = itens[escolhido]

    bloco_turma(
        chave=f"vigente_{item['file_id']}",
        notas=item["notas"],
        info_turma=item["info"],
        tipo=item["tipo"],
        modo="evolucao",
        historico=historico,
        rotulos=rotulos,
    )


def analisar_anos():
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
        notas=item["notas"],
        info_turma=item["info"],
        tipo=tipo_etapa,
        modo="evolucao",
        historico=historico,
        rotulos=rotulos,
    )


def analisar_turmas():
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

if tipo_analise == VIGENTE:
    analisar_vigente()
elif tipo_analise == ANOS:
    analisar_anos()
else:
    analisar_turmas()
