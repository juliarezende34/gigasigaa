"""
Componentes visuais da página "Análise de desempenho".
"""

import json
from html import escape

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from utils.analise_dados import (
    CORES_FAIXA,
    FAIXAS,
    LIMIAR_CELULA,
    LIMIAR_TENDENCIA,
    MAXIMO_DO_TIPO,
    classe_variacao,
    info_valor,
    indice_faixa,
    normalizar_matricula,
    percentuais_periodo,
    quadro_geral,
    resumo_comparacao,
    resumo_evolucao,
    serie_do_aluno,
    tendencia_acumulada,
)
from utils.componentes import mostrar_panorama_turma, obter_foto_aluno
from utils.processando_notas import processar_arquivo


# =============================================================================
# UTILITÁRIOS
# =============================================================================

def processar_upload(arq):
    """
    Lê e processa a planilha uma única vez por arquivo enviado.
    O resultado fica em cache na sessão (chave: file_id), então reruns
    causados por cliques no panorama não reprocessam o Excel.
    """
    cache = st.session_state.setdefault("_cache_analise", {})

    if arq.file_id not in cache:
        arquivo_df = pd.read_excel(arq)
        cache[arq.file_id] = processar_arquivo(arquivo_df, arq)

    return cache[arq.file_id]


def _fmt1(valor):
    """Número com 1 casa decimal e vírgula (padrão brasileiro)."""
    if valor is None or pd.isna(valor):
        return "—"

    return f"{valor:.1f}".replace(".", ",")


def _numero_ou_none(valor):
    return None if pd.isna(valor) else round(float(valor), 1)


CORES_CATEGORIA = {
    "Adequado": ("#DDF2E3", "#236238"),
    "Regular": ("#DCEAFF", "#20588C"),
    "Alerta": ("#FFE5A8", "#765B13"),
    "Atenção imediata": ("#FFB3B3", "#842B2B"),
}


# =============================================================================
# QUADRO GERAL DA TURMA POR DISCIPLINA
# =============================================================================

_CSS_TABELA = """
* { box-sizing: border-box; }
body { margin: 0; font-family: Arial, sans-serif; color: #263746; background: transparent; }
.painel { border: 1px solid #D9D9D9; border-radius: 10px; padding: 18px 20px; background: #fff; }
.titulo { font-size: 20px; font-weight: 700; }
.sub { font-size: 13px; color: #666; margin: 3px 0 12px; }
table { width: 100%; border-collapse: collapse; }
th { font-size: 12px; color: #555; text-align: center; padding: 8px 6px; border-bottom: 1px solid #E3E3E3; }
th.disc, td.disc { text-align: left; }
td { padding: 7px 6px; border-bottom: 1px solid #F0F0F0; text-align: center; font-size: 13px; }
td.disc { font-weight: 600; width: 24%; }
.barra { display: flex; height: 14px; border-radius: 7px; overflow: hidden; background: #F1F1F1; min-width: 160px; }
.chip { display: inline-block; min-width: 34px; padding: 4px 0; border-radius: 6px; font-weight: 700; }
.ponto { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; }
"""


def mostrar_quadro_geral(percentuais, maximo_pontos):
    """Distribuição dos alunos por faixa de aproveitamento, por disciplina."""
    quadro = quadro_geral(percentuais)

    cabecalho = "".join(
        f'<th><span class="ponto" style="background:{cor}"></span>'
        f"{faixa}</th>"
        for faixa, cor in zip(FAIXAS, CORES_FAIXA)
    )

    linhas = ""

    for _, linha in quadro.iterrows():
        total = sum(linha[f] for f in FAIXAS)

        barra = ""
        celulas = ""

        for faixa, cor in zip(FAIXAS, CORES_FAIXA):
            qtd = linha[faixa]

            if total and qtd:
                barra += (
                    f'<div style="width:{100 * qtd / total:.2f}%;'
                    f'background:{cor}"></div>'
                )

            celulas += (
                f'<td><span class="chip" style="background:{cor}">'
                f"{qtd}</span></td>"
            )

        linhas += (
            f'<tr><td class="disc">{escape(str(linha["Disciplina"]))}</td>'
            f'<td><div class="barra">{barra}</div></td>{celulas}</tr>'
        )

    corpo = f"""
    <div class="painel">
        <div class="titulo">Quadro geral da turma por disciplina</div>
        <div class="sub">
            Número de alunos por faixa de aproveitamento
            (% da nota máxima do período: {maximo_pontos} pontos).
        </div>
        <table>
            <thead><tr>
                <th class="disc">Disciplina</th>
                <th>Distribuição</th>
                {cabecalho}
            </tr></thead>
            <tbody>{linhas}</tbody>
        </table>
    </div>
    """

    html = (
        f"<!DOCTYPE html><html><head><meta charset='UTF-8'>"
        f"<style>{_CSS_TABELA}</style></head><body>{corpo}</body></html>"
    )

    components.html(
        html,
        height=130 + 42 * max(len(quadro), 1),
        scrolling=False
    )


def mostrar_comparativo_turmas(medias, abaixo):
    """Média percentual por disciplina em cada turma (e quantos < 60%)."""
    cabecalho = "".join(f"<th>{escape(str(t))}</th>" for t in medias.columns)
    linhas = ""

    for disciplina, linha in medias.iterrows():
        celulas = ""

        for turma in medias.columns:
            media = linha[turma]

            if pd.isna(media):
                celulas += "<td>—</td>"
                continue

            cor = CORES_FAIXA[indice_faixa(media)]
            qtd = abaixo.loc[disciplina, turma]

            celulas += (
                f'<td><span class="chip" style="background:{cor};'
                f'min-width:64px">{_fmt1(media)}%</span>'
                f'<div style="font-size:11px;color:#666;margin-top:3px">'
                f"{int(qtd)} abaixo de 60%</div></td>"
            )

        linhas += (
            f'<tr><td class="disc">{escape(str(disciplina))}</td>'
            f"{celulas}</tr>"
        )

    corpo = f"""
    <div class="painel">
        <div class="titulo">Comparativo entre turmas</div>
        <div class="sub">
            Média da turma em cada disciplina (% da nota máxima) e
            quantidade de alunos abaixo de 60%.
        </div>
        <table>
            <thead><tr><th class="disc">Disciplina</th>{cabecalho}</tr></thead>
            <tbody>{linhas}</tbody>
        </table>
    </div>
    """

    html = (
        f"<!DOCTYPE html><html><head><meta charset='UTF-8'>"
        f"<style>{_CSS_TABELA}</style></head><body>{corpo}</body></html>"
    )

    components.html(
        html,
        height=130 + 58 * max(len(medias), 1),
        scrolling=False
    )


# =============================================================================
# MODAL DO ALUNO: MAPA DE EVOLUÇÃO
# =============================================================================

_MODELO_EVOLUCAO = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font-family: Arial, sans-serif; color: #263746; background: transparent; }
  .cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 14px; }
  .card { border: 1px solid #E3E3E3; border-radius: 12px; padding: 12px 14px; background: #fff; }
  .card .rotulo { font-size: 12px; color: #666; }
  .card .valor { font-size: 24px; font-weight: 700; margin-top: 4px; }
  .painel { border: 1px solid #E3E3E3; border-radius: 12px; padding: 16px 18px; background: #fff; margin-bottom: 14px; }
  .topo { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
  .titulo { font-size: 16px; font-weight: 700; }
  .sub { font-size: 12px; color: #666; margin-top: 3px; }
  .legenda { display: flex; gap: 14px; font-size: 12px; align-items: center; }
  .legenda i { display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 5px; vertical-align: -1px; }
  table { width: 100%; border-collapse: separate; border-spacing: 0 6px; margin-top: 8px; }
  th { font-size: 12px; color: #666; font-weight: 700; text-align: center; padding: 4px; }
  th.disc, td.disc { text-align: left; }
  td { text-align: center; padding: 0 4px; }
  td.disc { font-size: 13px; padding-left: 8px; }
  tr.linha { cursor: pointer; }
  tr.linha:hover td.disc { text-decoration: underline; }
  tr.linha.ativa td.disc { font-weight: 700; }
  .pill { display: inline-block; min-width: 52px; padding: 7px 0; border-radius: 8px; border: 1px solid #D8D8D8; background: #F1F1F1; font-size: 13px; font-weight: 600; }
  .pill.melhora { background: #DDF2E3; border-color: #A9D8B8; }
  .pill.queda { background: #FFF1CC; border-color: #EBCB70; }
  .pill.vazio { background: transparent; border-color: transparent; color: #aaa; }
  .tend { font-size: 13px; font-weight: 700; }
  .tend.melhora { color: #3E9B58; }
  .tend.queda { color: #C9921A; }
  .tend.estavel, .tend.vazio { color: #263746; }
  #grafico { min-height: 230px; margin-top: 6px; }
  #grafico .dica { color: #888; font-size: 13px; padding: 90px 0; text-align: center; }
</style>
</head>
<body>
__CARDS__
<div class="painel">
  <div class="topo">
    <div>
      <div class="titulo">__TITULO__</div>
      <div class="sub">__SUBTITULO__</div>
    </div>
    <div class="legenda">__LEGENDA__</div>
  </div>
  <table>
    <thead><tr>__CABECALHO__</tr></thead>
    <tbody>__LINHAS__</tbody>
  </table>
</div>
__GRAFICO__
<script>
  const DADOS = __DADOS__;

  function esc(t) {
    return String(t).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function desenhar(i) {
    const alvo = document.getElementById("grafico");
    if (!alvo) return;

    const linha = DADOS.linhas[i];
    const cols = DADOS.colunas;
    const W = 640, H = 230, m = { l: 40, r: 20, t: 18, b: 34 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const x = function (k) { return m.l + (cols.length === 1 ? iw / 2 : iw * k / (cols.length - 1)); };
    const y = function (v) { return m.t + ih * (1 - v / 100); };

    let s = "";
    [0, 40, 60, 100].forEach(function (v) {
      const ref = (v === 40 || v === 60);
      s += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + y(v) + '" y2="' + y(v) +
           '" stroke="' + (ref ? "#E3B4B4" : "#E6E6E6") + '"' + (ref ? ' stroke-dasharray="4 4"' : "") + "/>" +
           '<text x="' + (m.l - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end" font-size="11" fill="#888">' + v + "</text>";
    });

    const pontos = linha.valores.map(function (v, k) { return v === null ? null : [x(k), y(v), v]; });
    const seq = pontos.filter(function (p) { return p; }).map(function (p) { return p[0] + "," + p[1]; }).join(" ");
    s += '<polyline points="' + seq + '" fill="none" stroke="#3B6EA8" stroke-width="2.5"/>';

    pontos.forEach(function (p) {
      if (!p) return;
      s += '<circle cx="' + p[0] + '" cy="' + p[1] + '" r="4.5" fill="#3B6EA8"/>' +
           '<text x="' + p[0] + '" y="' + (p[1] - 10) + '" text-anchor="middle" font-size="12" font-weight="700" fill="#263746">' +
           Math.round(p[2]) + "</text>";
    });

    cols.forEach(function (c, k) {
      s += '<text x="' + x(k) + '" y="' + (H - 10) + '" text-anchor="middle" font-size="12" fill="#555">' + esc(c) + "</text>";
    });

    document.getElementById("graf-titulo").textContent = "Trajetória — " + linha.disciplina;
    document.getElementById("graf-sub").textContent =
      "Percentual da nota máxima em cada período. Linhas tracejadas: 40% e 60%.";
    alvo.innerHTML = '<svg viewBox="0 0 ' + W + " " + H + '" width="100%">' + s + "</svg>";
  }

  document.querySelectorAll("tr.linha").forEach(function (tr) {
    tr.addEventListener("click", function () {
      document.querySelectorAll("tr.linha").forEach(function (x) { x.classList.remove("ativa"); });
      tr.classList.add("ativa");
      desenhar(Number(tr.dataset.i));
    });
  });
</script>
</body>
</html>
"""

_GRAFICO = """
<div class="painel">
  <div class="titulo" id="graf-titulo">Trajetória por disciplina</div>
  <div class="sub" id="graf-sub">Clique em uma disciplina na tabela para ver a trajetória.</div>
  <div id="grafico"><div class="dica">Nenhuma disciplina selecionada.</div></div>
</div>
"""


def _formatar_delta(delta):
    inteiro = round(delta)
    return f"+{inteiro}" if inteiro > 0 else f"{inteiro}"


def html_evolucao(colunas, linhas, cards, modo="evolucao"):
    """
    Monta o HTML do mapa de evolução (cards + tabela + trajetória).

    colunas : rótulos dos períodos (modo "evolucao") ou
              ["Aluno", "Turma", "Todas as turmas"] (modo "comparacao").
    linhas  : lista de {"disciplina": str, "valores": [float | None, ...]}
    cards   : lista de (rótulo, valor já formatado)
    """
    comparacao = modo == "comparacao"

    if comparacao:
        titulo = "Desempenho por disciplina"
        subtitulo = "Percentual da nota máxima do período, comparado com a turma."
        rotulos_legenda = [
            ("#5BB36B", "acima da turma"),
            ("#F4C542", "abaixo da turma"),
            ("#E5E5E5", "na média"),
        ]
        cabecalho_tendencia = "Aluno vs. turma"
        limiar_tendencia = LIMIAR_CELULA
    else:
        titulo = "Mapa de evolução por disciplina"
        subtitulo = "Clique em uma disciplina para examinar sua trajetória."
        rotulos_legenda = [
            ("#5BB36B", "melhora"),
            ("#F4C542", "queda"),
            ("#E5E5E5", "estabilidade"),
        ]
        cabecalho_tendencia = "Tendência"
        limiar_tendencia = LIMIAR_TENDENCIA

    legenda = "".join(
        f'<span><i style="background:{cor}"></i>{texto}</span>'
        for cor, texto in rotulos_legenda
    )

    cabecalho = (
        '<th class="disc">Disciplina</th>'
        + "".join(f"<th>{escape(str(c))}</th>" for c in colunas)
        + f"<th>{cabecalho_tendencia}</th>"
    )

    corpo_linhas = ""

    for i, linha in enumerate(linhas):
        valores = linha["valores"]
        celulas = ""

        if comparacao:
            aluno, turma = valores[0], valores[1]
            delta = (
                None if aluno is None or turma is None else aluno - turma
            )
        else:
            delta = tendencia_acumulada(
                [float("nan") if v is None else v for v in valores]
            )

        anterior = None

        for k, valor in enumerate(valores):
            if valor is None:
                celulas += '<td><span class="pill vazio">—</span></td>'
                continue

            if comparacao:
                classe = (
                    classe_variacao(delta, LIMIAR_CELULA) if k == 0 else ""
                )
            elif anterior is None:
                classe = ""
            else:
                classe = classe_variacao(valor - anterior, LIMIAR_CELULA)

            anterior = valor

            if classe in ("estavel", "vazio"):
                classe = ""

            celulas += (
                f'<td><span class="pill {classe}">{valor:.0f}</span></td>'
            )

        classe_t = classe_variacao(delta, limiar_tendencia)

        if classe_t == "vazio":
            tendencia = '<span class="tend vazio">—</span>'
        else:
            seta = {"melhora": "▲", "queda": "▼", "estavel": "→"}[classe_t]
            tendencia = (
                f'<span class="tend {classe_t}">'
                f"{seta} {_formatar_delta(delta)}</span>"
            )

        atributo_linha = (
            f'class="linha" data-i="{i}"' if not comparacao else ""
        )

        corpo_linhas += (
            f"<tr {atributo_linha}>"
            f'<td class="disc">{escape(str(linha["disciplina"]))}</td>'
            f"{celulas}<td>{tendencia}</td></tr>"
        )

    cards_html = '<div class="cards">' + "".join(
        f'<div class="card"><div class="rotulo">{escape(rotulo)}</div>'
        f'<div class="valor">{escape(valor)}</div></div>'
        for rotulo, valor in cards
    ) + "</div>"

    dados = json.dumps(
        {"colunas": list(colunas), "linhas": linhas},
        ensure_ascii=False
    ).replace("</", "<\\/")

    return (
        _MODELO_EVOLUCAO
        .replace("__CARDS__", cards_html)
        .replace("__TITULO__", titulo)
        .replace("__SUBTITULO__", subtitulo)
        .replace("__LEGENDA__", legenda)
        .replace("__CABECALHO__", cabecalho)
        .replace("__LINHAS__", corpo_linhas)
        .replace("__GRAFICO__", "" if comparacao else _GRAFICO)
        .replace("__DADOS__", dados)
    )


def _linhas_para_html(tabela):
    return [
        {
            "disciplina": disciplina,
            "valores": [_numero_ou_none(v) for v in linha.values],
        }
        for disciplina, linha in tabela.iterrows()
    ]


def _cards_evolucao(resumo):
    if resumo["total"]:
        em_melhora = f"{resumo['em_melhora']} / {resumo['total']}"
    else:
        em_melhora = "—"

    return [
        ("Média inicial", _fmt1(resumo["media_inicial"])),
        ("Média atual", _fmt1(resumo["media_atual"])),
        ("Disciplinas em melhora", em_melhora),
        ("Disciplinas em atenção", str(resumo["em_atencao"])),
    ]


def _cards_comparacao(resumo):
    return [
        ("Média do aluno", _fmt1(resumo["media_aluno"])),
        ("Média da turma", _fmt1(resumo["media_turma"])),
        (
            "Acima da turma",
            f"{resumo['acima']} / {resumo['total']}"
        ),
        ("Abaixo de 60%", str(resumo["abaixo_60"])),
    ]


# =============================================================================
# MODAL
# =============================================================================

def abrir_modal_aluno(aluno, info_turma, html, altura, naapi, vulneraveis):
    """
    Abre o modal do aluno: foto, informações e mapa de evolução.

    aluno : linha de alunos_classificados (devolvido pelo panorama)
    html  : HTML do mapa de evolução (html_evolucao)
    """
    nome = str(aluno["Nome do Aluno"]).strip()
    categoria = aluno["Categoria"]
    fundo, texto = CORES_CATEGORIA[categoria]

    @st.dialog(nome, width="large")
    def _modal():
        coluna_foto, coluna_info = st.columns([1, 3])

        with coluna_foto:
            foto = obter_foto_aluno(nome)

            if foto is not None:
                st.image(foto, width=150)
            else:
                st.caption("Sem foto")

        with coluna_info:
            st.markdown(
                f"**Matrícula:** {escape(str(aluno['Matricula']))} · "
                f"**Curso:** {escape(info_valor(info_turma, 'Nível'))} · "
                f"**Turma:** {escape(info_valor(info_turma, 'Turma:'))} · "
                f"**Período letivo:** "
                f"{escape(info_valor(info_turma, 'Período Letivo:'))}"
            )

            chips = (
                f'<span style="background:{fundo};color:{texto};'
                f'padding:3px 10px;border-radius:6px;font-weight:700;'
                f'font-size:13px">{categoria}</span>'
            )

            if nome.upper() in naapi:
                chips += (
                    ' <span style="background:#E8E0F5;color:#4B3A7A;'
                    'padding:3px 10px;border-radius:6px;font-weight:700;'
                    'font-size:13px">NAAPI</span>'
                )

            if nome.upper() in vulneraveis:
                chips += (
                    ' <span style="background:#F5E0E0;color:#7A3A3A;'
                    'padding:3px 10px;border-radius:6px;font-weight:700;'
                    'font-size:13px">Vulnerável</span>'
                )

            st.markdown(chips, unsafe_allow_html=True)

            st.markdown(
                f"**Média no período:** {_fmt1(aluno['Media_Geral'])}% · "
                f"**Faltas:** {aluno['Total_Faltas']:g}"
            )

        components.html(html, height=altura, scrolling=False)

    _modal()


# =============================================================================
# BLOCO COMPLETO DE UMA TURMA
# =============================================================================

def bloco_turma(
    chave,
    notas,
    info_turma,
    tipo,
    modo="evolucao",
    historico=None,
    rotulos=None,
    medias_todas=None,
):
    """
    Renderiza, para uma turma: cabeçalho, NAAPI/vulneráveis, panorama
    clicável, quadro geral por disciplina e o modal do aluno.

    modo "evolucao"   : o modal mostra a evolução ao longo de `rotulos`
                        (exige `historico`, de montar_historico).
    modo "comparacao" : o modal compara o aluno com a turma e com
                        `medias_todas` (Series disciplina -> média).
    """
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

    col5, col6 = st.columns(2)
    key_naapi = f"naapi_{chave}"
    key_vulneraveis = f"vulneraveis_{chave}"
    nomes = notas["Nome do Aluno"].unique()

    with col5:
        st.multiselect(
            "Alunos assistidos pelo NAAPI:", nomes, key=key_naapi
        )

    with col6:
        st.multiselect(
            "Alunos vulneráveis:", nomes, key=key_vulneraveis
        )

    naapi = st.session_state.get(key_naapi, [])
    vulneraveis = st.session_state.get(key_vulneraveis, [])

    st.divider()

    # ---------------------------------------------------------
    # Panorama (clicável)
    # ---------------------------------------------------------

    chave_clique = f"clique_{chave}"

    alunos = mostrar_panorama_turma(
        notas,
        tipo,
        alunos_naapi=naapi,
        alunos_vulneraveis=vulneraveis,
        chave_clique=chave_clique,
    )

    # ---------------------------------------------------------
    # Clique em um aluno -> modal
    # ---------------------------------------------------------

    clique = st.session_state.get(chave_clique)
    chave_visto = f"{chave_clique}__visto"

    if clique and clique.get("n") != st.session_state.get(chave_visto):
        # Marca como tratado: reruns seguintes não reabrem o modal
        st.session_state[chave_visto] = clique.get("n")

        matricula = normalizar_matricula(clique["valor"])
        selecao = alunos[
            alunos["Matricula"].map(normalizar_matricula) == matricula
        ]

        if not selecao.empty:
            aluno = selecao.iloc[0]

            if modo == "evolucao":
                tabela = serie_do_aluno(historico, matricula, rotulos)
                html = html_evolucao(
                    rotulos,
                    _linhas_para_html(tabela),
                    _cards_evolucao(resumo_evolucao(tabela)),
                    modo="evolucao",
                )
                altura = 600 + 44 * len(tabela)
            else:
                percentuais = percentuais_periodo(notas, tipo)
                do_aluno = (
                    percentuais[percentuais["Matricula"] == matricula]
                    .set_index("Disciplina")["Percentual"]
                )
                medias_turma = (
                    percentuais.groupby("Disciplina")["Percentual"].mean()
                )
                linhas = [
                    {
                        "disciplina": disciplina,
                        "valores": [
                            _numero_ou_none(valor),
                            _numero_ou_none(
                                medias_turma.get(disciplina, float("nan"))
                            ),
                            _numero_ou_none(
                                medias_todas.get(disciplina, float("nan"))
                            ),
                        ],
                    }
                    for disciplina, valor in do_aluno.items()
                ]
                html = html_evolucao(
                    ["Aluno", "Turma", "Todas as turmas"],
                    linhas,
                    _cards_comparacao(
                        resumo_comparacao(do_aluno, medias_turma)
                    ),
                    modo="comparacao",
                )
                altura = 330 + 44 * len(linhas)

            abrir_modal_aluno(
                aluno,
                info_turma,
                html,
                altura,
                {str(n).strip().upper() for n in naapi},
                {str(n).strip().upper() for n in vulneraveis},
            )

    # ---------------------------------------------------------
    # Quadro geral por disciplina
    # ---------------------------------------------------------

    st.divider()

    mostrar_quadro_geral(
        percentuais_periodo(notas, tipo),
        MAXIMO_DO_TIPO[tipo],
    )

    return alunos

