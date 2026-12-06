"""
Regras de negócio da página "Análise de desempenho".

Nada aqui depende do Streamlit: são funções puras sobre DataFrames,
o que facilita testar e reaproveitar.

Formato esperado das notas (o mesmo que processar_arquivo já entrega):
    colunas "Matricula", "Nome do Aluno", "Disciplina", "Nota", "Total Faltas"
Formato esperado de info_turma:
    DataFrame de 1 linha com "Nível", "Turma:", "Etapa:", "Período Letivo:"
"""

import re
import unicodedata

import pandas as pd

# =============================================================================
# TIPOS DE ETAPA (mesmos textos e máximos usados em conselho.py)
# =============================================================================

TIPOS = [
    "1º bimestre - Máximo 20 pontos",
    "2º bimestre - Máximo 30 pontos",
    "3º bimestre - Máximo 20 pontos",
    "4º bimestre - Máximo 30 pontos"#,
    # "Semestral: 1º + 2º - Máximo 50 pontos",
    # "Anual: 1º + 2º + 3º + 4º - Máximo 100 pontos",
]

TIPOS_BIMESTRES = TIPOS[:4]

ETAPA_DO_TIPO = dict(zip(
    TIPOS,
    [
        "1º Bimestre",
        "2º Bimestre",
        "3º Bimestre",
        "4º Bimestre"#,
        # "1º + 2º Bimestre",
        # "Nota Final",
    ],
))

MAXIMO_DO_TIPO = dict(zip(TIPOS, [20, 30, 20, 30, 50, 100]))

ROTULO_CURTO = {
    "1º Bimestre": "B1",
    "2º Bimestre": "B2",
    "3º Bimestre": "B3",
    "4º Bimestre": "B4"#,
    # "1º + 2º Bimestre": "1º+2º",
    # "Nota Final": "Final",
}

# =============================================================================
# FAIXAS DE APROVEITAMENTO (% da nota máxima do período)
# =============================================================================

FAIXAS = ["0–39%", "40–59%", "≥ 60%"]
CORES_FAIXA = ["#FFB3B3", "#FFE5A8", "#DDF2E3"]


def indice_faixa(percentual):
    """0 = abaixo de 40%, 1 = de 40% a 59,9%, 2 = 60% ou mais."""
    if percentual < 40:
        return 0
    if percentual < 60:
        return 1
    return 2


# =============================================================================
# LIMIARES DE VARIAÇÃO (em pontos percentuais)
#
# Inferidos do modelo visual: nas células, variações de 3 p.p. ou mais
# ganham cor (2 p.p. é "estabilidade"); na tendência acumulada, só 5 p.p.
# ou mais recebe seta e cor (-4 ainda aparece como "→").
# =============================================================================

LIMIAR_CELULA = 3
LIMIAR_TENDENCIA = 5

# Abaixo disso o percentual atual já conta como "em atenção"
PERCENTUAL_CRITICO = 40


# =============================================================================
# LEITURA DAS INFORMAÇÕES DA TURMA / NORMALIZAÇÃO
# =============================================================================

def info_valor(info_turma, chave):
    """Lê um campo do DataFrame info_turma como texto limpo."""
    return str(info_turma[chave].iloc[0]).strip()


def normalizar_matricula(valor):
    """Padroniza matrículas ('123', 123 e '123.0' viram '123')."""
    texto = str(valor).strip()

    if texto.endswith(".0"):
        texto = texto[:-2]

    return texto


# =============================================================================
# NOMES DE DISCIPLINAS ENTRE SÉRIES
#
# O nome da mesma disciplina muda conforme a série e o ano da planilha:
#   "MATEMÁTICA 1 (133,33H)", "MATEMÁTICA 2 (100H)", "MATEMÁTICA 3 (66,67H)"
#   "FILOSOFIA (66,67H) - 1SERIE", "FILOSOFIA - 2 SÉRIE"
#   "LINGUA ESTRANGEIRA: INGLÊS 1 (66,67)", "LÍNGUA ESTRANGEIRA: INGLÊS 3"
# Para comparar entre anos/turmas, todos viram o "nome-base": sem código,
# carga horária, indicação de série/ano, numeração final (1, 2, I, II...).
# =============================================================================

# Casos que a regra automática não resolve. Chave e valor devem estar
# sem acento e em maiúsculas. Exemplo:
#   {"FUNDAMENTOS DE PROGRAMACAO": "LINGUAGEM DE PROGRAMACAO"}
EQUIVALENCIAS_DISCIPLINAS = {}

_CODIGO = re.compile(r"^\s*\d[A-Z]{1,6}[.\-]\d{1,4}\s*[-–:]*\s*", re.I)
_PARENTESES_COM_NUMERO = re.compile(r"\([^)]*\d[^)]*\)")
_SERIE = re.compile(r"[-–]?\s*\b\d\s*[ªº]?\s*S[ÉE]RIE\b", re.I)
_ANO = re.compile(r"[-–]?\s*\b\d\s*[ªº]?\s*ANO\b", re.I)
_NUMERO_FINAL = re.compile(r"\s+(?:\d{1,2}|I{1,3}|IV)$", re.I)
_SEPARADOR_FINAL = re.compile(r"[\s\-–:]+$")

# Disciplina que ficou só com o código, sem nome (ex.: "5FG-018")
_SO_CODIGO = re.compile(r"^\s*\d[A-Z]{1,6}[.\-]\d{1,4}\s*$", re.I)


def _sem_acentos(texto):
    decomposto = unicodedata.normalize("NFKD", texto)

    return "".join(c for c in decomposto if not unicodedata.combining(c))


def nome_base_disciplina(nome):
    """
    Remove do nome o que varia entre séries, mantendo acentos e caixa.
    'MATEMÁTICA 2 (100H)' -> 'MATEMÁTICA'
    """
    texto = str(nome)

    texto = _CODIGO.sub("", texto)
    texto = _PARENTESES_COM_NUMERO.sub(" ", texto)
    texto = _SERIE.sub(" ", texto)
    texto = _ANO.sub(" ", texto)

    anterior = None

    while anterior != texto:
        anterior = texto
        texto = _SEPARADOR_FINAL.sub("", texto)
        texto = _NUMERO_FINAL.sub("", texto)

    texto = " ".join(texto.split())

    # Um código solto ("5FG-018") não tem nome-base: mantém como está
    return texto or str(nome).strip()


def chave_disciplina(nome):
    """Identificador comparável: nome-base, sem acentos, em maiúsculas."""
    chave = _sem_acentos(nome_base_disciplina(nome)).upper()

    return EQUIVALENCIAS_DISCIPLINAS.get(chave, chave)


def _nomes_do_item(item):
    return list(item["notas"]["Disciplina"].dropna().unique())


def _nome_exibido_por_chave(itens):
    """Nome-base exibido para cada chave: o do período mais recente."""
    exibidos = {}

    def acentos(texto):
        return len(unicodedata.normalize("NFKD", texto)) - len(texto)

    for item in itens:
        for nome in _nomes_do_item(item):
            chave = chave_disciplina(nome)
            base = nome_base_disciplina(nome)

            # O mais recente vence, exceto se perderia os acentos
            # (ex.: "LINGUA" em vez de "LÍNGUA")
            if chave not in exibidos or acentos(base) >= acentos(exibidos[chave]):
                exibidos[chave] = base

    return exibidos


def unificar_disciplinas(itens):
    """
    Troca, em cada item, os nomes das disciplinas pelo nome-base, para que
    "MATEMÁTICA 1", "MATEMÁTICA 2" e "MATEMÁTICA 3" sejam a mesma linha.

    itens: lista de dicts {"arquivo", "notas", ...} em ordem cronológica.
    Retorna (itens_novos, avisos). Os itens originais não são alterados.

    Se, dentro de um mesmo arquivo, duas disciplinas diferentes resultarem
    no mesmo nome-base, elas ficam com o nome original e um aviso é gerado.
    """
    exibidos = _nome_exibido_por_chave(itens)
    novos = []
    avisos = []

    for item in itens:
        sem_nome = [
            nome for nome in _nomes_do_item(item)
            if _SO_CODIGO.match(str(nome))
        ]

        if sem_nome:
            avisos.append(
                f"No arquivo **{item['arquivo']}**, as disciplinas "
                f"{', '.join(map(str, sem_nome))} aparecem com o código no "
                f"lugar do nome e só serão comparadas com o mesmo código "
                f"em outros arquivos. Inclua-as em DISCIPLINAS "
                f"(processando_notas.py) ou confira a legenda da planilha."
            )

        por_chave = {}

        for nome in _nomes_do_item(item):
            por_chave.setdefault(chave_disciplina(nome), []).append(nome)

        mapa = {}

        for chave, originais in por_chave.items():
            if len(originais) > 1:
                avisos.append(
                    f"No arquivo **{item['arquivo']}**, as disciplinas "
                    f"{', '.join(originais)} têm o mesmo nome-base e foram "
                    f"mantidas separadas."
                )
                continue

            mapa[originais[0]] = exibidos[chave]

        novo = dict(item)
        novo["notas"] = item["notas"].assign(
            Disciplina=item["notas"]["Disciplina"].map(
                lambda n: mapa.get(n, n)
            )
        )
        novos.append(novo)

    return novos, avisos


def tabela_equivalencias(itens, rotulos):
    """
    Quadro de conferência: uma linha por disciplina-base e, em cada coluna
    (período ou turma), o nome original que foi agrupado nela.
    Recebe os itens ANTES de unificar_disciplinas.
    """
    exibidos = _nome_exibido_por_chave(itens)
    linhas = {}

    for item, rotulo in zip(itens, rotulos):
        for nome in _nomes_do_item(item):
            chave = chave_disciplina(nome)
            linhas.setdefault(chave, {})[rotulo] = str(nome).strip()

    quadro = pd.DataFrame.from_dict(linhas, orient="index")
    quadro = quadro.reindex(columns=list(rotulos))
    quadro.index = [exibidos[chave] for chave in quadro.index]
    quadro.index.name = "Disciplina"

    # Disciplinas presentes em mais períodos primeiro
    ordem = quadro.notna().sum(axis=1).sort_values(
        ascending=False, kind="stable"
    ).index

    return quadro.loc[ordem].fillna("—")


# =============================================================================
# PERCENTUAIS
# =============================================================================

def percentuais_periodo(notas, tipo):
    """
    Converte as notas de um período em percentual da nota máxima.

    Retorna um DataFrame longo:
        Matricula | Nome do Aluno | Disciplina | Percentual
    """
    maximo = MAXIMO_DO_TIPO[tipo]

    dados = notas[
        ["Matricula", "Nome do Aluno", "Disciplina", "Nota"]
    ].copy()

    nota = dados["Nota"]

    if not pd.api.types.is_numeric_dtype(nota):
        # Notas como "15,5" (texto com vírgula) também são aceitas
        nota = nota.astype(str).str.replace(",", ".", regex=False)

    dados["Nota"] = pd.to_numeric(nota, errors="coerce")
    dados = dados.dropna(subset=["Nota", "Disciplina"])

    dados["Matricula"] = dados["Matricula"].map(normalizar_matricula)
    dados["Nome do Aluno"] = (
        dados["Nome do Aluno"].astype(str).str.strip()
    )
    dados["Percentual"] = dados["Nota"] / maximo * 100

    return (
        dados
        .drop_duplicates(["Matricula", "Disciplina"], keep="first")
        .drop(columns="Nota")
        .reset_index(drop=True)
    )


def montar_historico(periodos):
    """
    Junta vários períodos em um único DataFrame longo.

    periodos: lista de (rotulo, tipo, notas), na ordem cronológica.
    Acrescenta a coluna "Periodo" com o rótulo de cada período.
    """
    partes = []

    for rotulo, tipo, notas in periodos:
        parte = percentuais_periodo(notas, tipo)
        parte["Periodo"] = rotulo
        partes.append(parte)

    return pd.concat(partes, ignore_index=True)


# =============================================================================
# QUADRO GERAL DA TURMA POR DISCIPLINA
# =============================================================================

def quadro_geral(percentuais):
    """
    Conta os alunos de cada disciplina nas três faixas de aproveitamento.

    Retorna: Disciplina | 0–39% | 40–59% | ≥ 60%
    """
    linhas = []

    for disciplina in pd.unique(percentuais["Disciplina"]):
        valores = percentuais.loc[
            percentuais["Disciplina"] == disciplina,
            "Percentual"
        ]

        linhas.append({
            "Disciplina": disciplina,
            FAIXAS[0]: int((valores < 40).sum()),
            FAIXAS[1]: int(((valores >= 40) & (valores < 60)).sum()),
            FAIXAS[2]: int((valores >= 60).sum()),
        })

    return pd.DataFrame(
        linhas,
        columns=["Disciplina"] + FAIXAS
    )


def comparativo_turmas(percentuais_por_turma):
    """
    Compara disciplinas entre turmas.

    percentuais_por_turma: dict {nome_da_turma: DataFrame de percentuais}

    Retorna dois DataFrames (disciplinas nas linhas, turmas nas colunas):
        medias  -> média percentual da turma na disciplina
        abaixo  -> nº de alunos abaixo de 60% na disciplina
    """
    medias = {}
    abaixo = {}

    for turma, dados in percentuais_por_turma.items():
        grupo = dados.groupby("Disciplina", sort=False)["Percentual"]
        medias[turma] = grupo.mean()
        abaixo[turma] = grupo.apply(lambda x: int((x < 60).sum()))

    return pd.DataFrame(medias), pd.DataFrame(abaixo)


# =============================================================================
# EVOLUÇÃO DO ALUNO
# =============================================================================

def serie_do_aluno(historico, matricula, rotulos):
    """
    Tabela do aluno: uma linha por disciplina, uma coluna por período.
    Períodos sem nota ficam como NaN.
    """
    ordem = list(pd.unique(historico["Disciplina"]))

    do_aluno = historico[historico["Matricula"] == matricula]

    tabela = do_aluno.pivot_table(
        index="Disciplina",
        columns="Periodo",
        values="Percentual",
        aggfunc="first"
    )

    tabela = tabela.reindex(
        index=[d for d in ordem if d in tabela.index],
        columns=rotulos
    )

    # Disciplinas com mais períodos primeiro (em análises entre anos, as
    # que se repetem em todas as séries ficam no topo). A ordem original
    # é mantida entre as que têm a mesma quantidade de períodos.
    quantidade = tabela.notna().sum(axis=1)

    return tabela.loc[
        quantidade.sort_values(ascending=False, kind="stable").index
    ]


def tendencia_acumulada(valores):
    """
    Evolução acumulada: soma das variações (em pontos percentuais) de um
    período para o seguinte, ignorando períodos sem nota.

    Observação: como é uma soma de diferenças consecutivas, o resultado
    equivale a (último percentual - primeiro percentual).
    Retorna None quando há menos de dois períodos com nota.
    """
    validos = [v for v in valores if pd.notna(v)]

    if len(validos) < 2:
        return None

    return sum(b - a for a, b in zip(validos, validos[1:]))


def classe_variacao(delta, limiar):
    """'melhora', 'queda' ou 'estavel' conforme o limiar em p.p."""
    if delta is None or pd.isna(delta):
        return "vazio"

    if delta >= limiar:
        return "melhora"

    if delta <= -limiar:
        return "queda"

    return "estavel"


def _media_coluna(tabela, rotulo):
    return tabela[rotulo].mean()


def resumo_evolucao(tabela):
    """
    Números dos cards do topo do modal (modo evolução).

    - media_inicial / media_atual: média do primeiro e do último período
      em que o aluno tem notas;
    - abaixo_40 / de_40_a_59 / de_60_ou_mais: quantas disciplinas estão em
      cada faixa de aproveitamento no período atual (o mesmo período da
      média atual): < 40%, de 40% a 59,9% e 60% ou mais, as mesmas faixas
      do quadro geral da turma;
    - em_melhora, em_atencao, total: não aparecem mais nos cards, mas foram
      mantidos caso outra parte do código ainda use. Podem ser removidos.
    """
    colunas_com_nota = [
        c for c in tabela.columns if tabela[c].notna().any()
    ]

    if not colunas_com_nota:
        return {
            "media_inicial": None, "media_atual": None,
            "abaixo_40": 0, "de_40_a_59": 0, "de_60_ou_mais": 0,
            "em_melhora": 0, "em_atencao": 0, "total": 0,
        }

    em_melhora = 0
    em_atencao = 0
    total = 0

    for _, linha in tabela.iterrows():
        valores = list(linha.values)
        tendencia = tendencia_acumulada(valores)
        atual = next(
            (v for v in reversed(valores) if pd.notna(v)),
            None
        )

        if tendencia is not None:
            total += 1

            if tendencia >= LIMIAR_TENDENCIA:
                em_melhora += 1

        if (
            (tendencia is not None and tendencia <= -LIMIAR_TENDENCIA)
            or (atual is not None and atual < PERCENTUAL_CRITICO)
        ):
            em_atencao += 1

    # Disciplinas por faixa no período atual
    faixas = [
        indice_faixa(v)
        for v in tabela[colunas_com_nota[-1]].dropna()
    ]

    return {
        "media_inicial": _media_coluna(tabela, colunas_com_nota[0]),
        "media_atual": _media_coluna(tabela, colunas_com_nota[-1]),
        "abaixo_40": faixas.count(0),
        "de_40_a_59": faixas.count(1),
        "de_60_ou_mais": faixas.count(2),
        "em_melhora": em_melhora,
        "em_atencao": em_atencao,
        "total": total,
    }

def resumo_comparacao(valores_aluno, medias_turma):
    """
    Números dos cards do modal no modo "entre turmas".

    valores_aluno / medias_turma: Series indexadas por disciplina.
    """
    comuns = valores_aluno.index.intersection(medias_turma.index)
    aluno = valores_aluno.loc[comuns]
    turma = medias_turma.loc[comuns]

    return {
        "media_aluno": aluno.mean() if len(aluno) else None,
        "media_turma": turma.mean() if len(turma) else None,
        "acima": int(((aluno - turma) >= LIMIAR_CELULA).sum()),
        "total": int(len(comuns)),
        "abaixo_60": int((valores_aluno < 60).sum()),
    }


# =============================================================================
# VALIDAÇÃO DOS ARQUIVOS ENVIADOS
#
# Cada item é um dict: {"arquivo", "tipo", "info", "notas"}
# Todas as funções retornam (erros, avisos): erros impedem a análise,
# avisos apenas informam.
# =============================================================================

def _divergencias(itens, chave, descricao):
    """Erro quando os arquivos não compartilham o mesmo valor de um campo."""
    agrupado = {}

    for item in itens:
        valor = info_valor(item["info"], chave)
        agrupado.setdefault(valor, []).append(item["arquivo"])

    if len(agrupado) <= 1:
        return []

    detalhes = "; ".join(
        f"**{valor}** ({', '.join(arquivos)})"
        for valor, arquivos in agrupado.items()
    )

    return [
        f"Os arquivos devem ser {descricao}, "
        f"mas foram encontrados: {detalhes}."
    ]


def _duplicados(itens, chave, descricao):
    """Erro quando o mesmo valor de um campo aparece em mais de um arquivo."""
    agrupado = {}

    for item in itens:
        valor = info_valor(item["info"], chave)
        agrupado.setdefault(valor, []).append(item["arquivo"])

    return [
        f"{descricao.capitalize()} **{valor}** aparece em mais de um "
        f"arquivo: {', '.join(arquivos)}."
        for valor, arquivos in agrupado.items()
        if len(arquivos) > 1
    ]


def _erros_de_etapa(itens, tipo_unico=None):
    erros = []

    for item in itens:
        tipo = tipo_unico or item["tipo"]
        esperada = ETAPA_DO_TIPO[tipo]
        encontrada = info_valor(item["info"], "Etapa:")

        if encontrada != esperada:
            erros.append(
                f"**{item['arquivo']}** deveria ser da etapa "
                f"**{esperada}**, mas corresponde à etapa "
                f"**{encontrada}**."
            )

    return erros


def _avisos_de_cobertura(itens, avisar_disciplinas=True):
    """Avisa sobre alunos e disciplinas que não estão em todos os arquivos."""
    avisos = []

    if len(itens) < 2:
        return avisos

    matriculas = [
        set(normalizar_matricula(m) for m in item["notas"]["Matricula"])
        for item in itens
    ]
    todas = set.union(*matriculas)
    em_todas = set.intersection(*matriculas)

    if len(todas) > len(em_todas):
        avisos.append(
            f"{len(todas) - len(em_todas)} aluno(s) não aparecem em todos "
            f"os arquivos (transferência, entrada tardia ou evasão). "
            f"Eles terão células vazias nos períodos sem registro."
        )

    if not avisar_disciplinas:
        return avisos

    disciplinas = [
        set(item["notas"]["Disciplina"].dropna()) for item in itens
    ]
    todas_d = set.union(*disciplinas)
    em_todas_d = set.intersection(*disciplinas)

    if len(todas_d) > len(em_todas_d):
        faltantes = ", ".join(sorted(todas_d - em_todas_d))
        avisos.append(
            f"Algumas disciplinas não estão em todos os arquivos "
            f"({faltantes})."
        )

    return avisos


def validar_vigente(itens):
    """Ano vigente: bimestres de uma mesma turma, curso e período letivo."""
    erros = _erros_de_etapa(itens)

    erros += _divergencias(itens, "Turma:", "da mesma turma")
    erros += _divergencias(itens, "Período Letivo:", "do mesmo período letivo")
    erros += _divergencias(itens, "Nível", "do mesmo curso")

    avisos = [] if erros else _avisos_de_cobertura(itens)

    return erros, avisos


def validar_anos(itens, tipo):
    """
    Ao longo dos anos: mesma etapa em anos diferentes, mesmo curso e ao
    menos um aluno (matrícula) presente em mais de um arquivo.
    """
    erros = _erros_de_etapa(itens, tipo_unico=tipo)

    erros += _duplicados(itens, "Período Letivo:", "o período letivo")
    erros += _divergencias(itens, "Nível", "do mesmo curso")

    if not erros and len(itens) >= 2:
        contagem = {}

        for item in itens:
            for matricula in set(
                normalizar_matricula(m)
                for m in item["notas"]["Matricula"]
            ):
                contagem[matricula] = contagem.get(matricula, 0) + 1

        if not any(qtd >= 2 for qtd in contagem.values()):
            erros.append(
                "Nenhuma matrícula aparece em mais de um arquivo. "
                "Confira se as planilhas são da mesma turma/coorte."
            )

    # Entre anos diferentes é normal que cada série tenha disciplinas
    # próprias, então só os alunos entram no aviso de cobertura
    avisos = [] if erros else _avisos_de_cobertura(
        itens, avisar_disciplinas=False
    )

    return erros, avisos


def validar_turmas(itens, tipo):
    """Entre turmas: mesma etapa e mesmo período letivo, turmas distintas."""
    erros = _erros_de_etapa(itens, tipo_unico=tipo)

    erros += _divergencias(itens, "Período Letivo:", "do mesmo período letivo")
    erros += _duplicados(itens, "Turma:", "a turma")

    return erros, []
