import re
import pandas as pd
import openpyxl
from os import remove


# =========================================================
# MAPEAMENTO DOS CÓDIGOS DAS DISCIPLINAS
# =========================================================

DISCIPLINAS = {
    '5DFG.1': 'LÍNGUA PORTUGUESA',
    '5FG-011': 'BIOLOGIA',
    '5DIGD.2': 'FUNDAMENTOS DE PROGRAMAÇÃO',
    '5FG-013': 'FÍSICA',
    '5FG-016': 'MATEMÁTICA',
    '5DIGD.3': 'PROGRAMAÇÃO PARA WEB I',
    '5FG.001': 'ARTES',
    '5FG.002': 'EDUCAÇÃO FÍSICA 1',
    '5FG.008': 'GEOGRAFIA',
    '5FG-009': 'REDAÇÃO',
    '5FG.010': 'HISTÓRIA',
    '5FG.011': 'BIOLOGIA',
    '5FG.012': 'FILOSOFIA',
    '5FG.013': 'FÍSICA',
    '5FG.016': 'MATEMÁTICA',
    '5FG.019': 'QUÍMICA',
    '5FG.123': 'LINGUA ESTRANGEIRA: INGLÊS',
    '5PGTI.003': 'FUNDAMENTOS DE INFORMÁTICA',
    '5FG-019': 'QUÍMICA',
    "5DFG.3": "GEOGRAFIA 2",
    "5DFG.4": "FILOSOFIA 2",
    "5DIGD.4": "LINGUAGEM DE PROGRAMAÇÃO",
    "5DIGD.5": "ARQUITETURA E MANUTENÇÃO DE COMPUTADORES",
    "5DIGD.6": "PROGRAMAÇÃO PARA WEB II",
    "5FG.006": "QUÍMICA 2",
    "5FG-007": "EDUCAÇÃO FÍSICA 2",
    "5FG-008": "REDAÇÃO 2",
    "5FG.011": "HISTÓRIA 2",
    "5FG-012": "BIOLOGIA 2",
    "5FG-014": "FÍSICA 2",
    "5FG-017": "MATEMÁTICA 2",
    "5FG.125": "LÍNGUA PORTUGUESA 2",
    "5FG.127": "LINGUA ESTRANGEIRA: INGLÊS 2",
    "5PGTI.012": "BANCO DE DADOS",
    "5VEST.083": "EMPREENDEDORISMO"
}


# =========================================================
# LEGENDA DA PLANILHA
# =========================================================

def limpar_nome_legenda(nome):
    """
    Remove a carga horária do nome da disciplina.
    Ex.: 'MATEMÁTICA 3 (66,67H)' -> 'MATEMÁTICA 3'
    """

    nome = re.sub(r'\([^)]*\d[^)]*\)', ' ', str(nome))

    return ' '.join(nome.split())


def extrair_legenda(arquivo):
    """
    Lê a LEGENDA que fica no rodapé da planilha e devolve
    {código: nome da disciplina}.

    Serve para as disciplinas cujo código não está no dicionário
    DISCIPLINAS (ex.: as do 3º ano), que antes ficavam com o código
    no lugar do nome.
    """

    legenda = {}
    lendo = False

    for i in range(arquivo.shape[0]):
        codigo = arquivo.iat[i, 1]

        if not lendo:
            lendo = (codigo == 'LEGENDA')
            continue

        if pd.isna(codigo):
            break

        nome = arquivo.iat[i, 2]

        if pd.notna(nome):
            legenda[str(codigo).strip()] = limpar_nome_legenda(nome)

    return legenda


# =========================================================
# TRATAMENTO DO DATAFRAME PRINCIPAL
# =========================================================

def preparar_dataframe(arquivo):
    """
    Remove cabeçalho desnecessário e ajusta as colunas.
    """

    # Remove as 4 primeiras linhas do arquivo
    dados = arquivo.drop(arquivo.index[:4]).copy()

    # Remove linhas após "LEGENDA"
    for i in range(1, dados.shape[0]):
        if dados.iat[i, 1] == 'LEGENDA':
            dados.drop(dados.index[i:], inplace=True)
            break

    # Define a primeira linha como cabeçalho
    dados.columns = dados.iloc[0]

    # Remove a linha usada como cabeçalho
    dados = dados[1:]

    return dados


# =========================================================
# EXTRAÇÃO DOS CÓDIGOS DAS DISCIPLINAS
# =========================================================

def obter_codigos_disciplinas(dados):
    """
    Retorna apenas as colunas referentes às disciplinas.
    """

    colunas_ignorar = [
        'Matrícula',
        'Nome do aluno',
        'Nome do Aluno',
        'Situação',
        123,
        'Total Faltas'
    ]

    codigos = []

    for coluna in dados.columns:
        if pd.notna(coluna) and coluna not in colunas_ignorar:
            codigos.append(coluna)

    return codigos


# =========================================================
# PROCESSAMENTO DAS NOTAS
# =========================================================

def gerar_dataframe_notas(dados, lista_codigos, legenda=None):
    """
    Transforma o dataframe para o formato:
    matrícula | aluno | disciplina | nota
    """
    
    notas = pd.melt(
        dados,
        id_vars=['Matrícula', 'Nome do Aluno', 'Total Faltas'],
        value_vars=lista_codigos
    )

    # Remove notas inválidas
    notas = notas[notas['value'] != 'N']

    # Renomeia colunas
    notas.columns = [
        'Matricula',
        'Nome do Aluno',
        'Total Faltas',
        'Codigo',
        'Nota'
    ]

    # Algumas notas vêm como texto com vírgula (ex.: "15,5"). Sem trocar
    # a vírgula por ponto, a conversão as transformava em valor vazio.
    notas['Nota'] = pd.to_numeric(
        notas['Nota'].astype(str).str.replace(',', '.', regex=False),
        errors='coerce'
    )
    notas['Total Faltas'] = pd.to_numeric(notas['Total Faltas'], errors='coerce')

    # O dicionário DISCIPLINAS tem prioridade; a legenda da própria
    # planilha completa os códigos que ele não conhece
    nomes = {**(legenda or {}), **DISCIPLINAS}

    notas['Codigo'] = notas['Codigo'].replace(nomes)

    # Renomeia a coluna
    notas.rename(columns={'Codigo': 'Disciplina'}, inplace=True)

    return notas


# =========================================================
# LIMPEZA E PADRONIZAÇÃO DO CSV
# =========================================================

def limpar_csv_notas(caminho_csv):
    """
    Faz substituições de códigos e caracteres no CSV.
    """

    with open(caminho_csv, "r", encoding="utf-8") as f:
        conteudo = f.read()

    # Troca vírgula por ponto
    conteudo = conteudo.replace(',', '.')

    # Substituição dos códigos das disciplinas
    for codigo, disciplina in DISCIPLINAS.items():
        conteudo = conteudo.replace(codigo, disciplina)

    # Ajustes de caracteres
    conteudo = conteudo.replace('ó', 'o')
    conteudo = conteudo.replace('Ó', 'O')

    # Sobrescreve o arquivo
    with open(caminho_csv, 'w', encoding="utf-8") as f:
        f.write(conteudo)


# =========================================================
# EXTRAÇÃO DAS INFORMAÇÕES DA TURMA
# =========================================================

def extrair_info_turma(arquivo_upload):
    """
    Extrai as informações principais da turma
    a partir das primeiras linhas da planilha enviada.
    """

    # Garante que o ponteiro do arquivo esteja no início
    arquivo_upload.seek(0)

    # Lê as primeiras 5 linhas do arquivo .xls
    dados = pd.read_excel(
        arquivo_upload,
        header=None,
        nrows=5,
        engine="xlrd"
    )

    # Converte para lista de linhas
    rows = dados.values.tolist()

    # Monta dicionário
    info_turma = {
        'Nível': [
            ''.join(i + ' ' for i in rows[0][3].split()[3:6])
        ],

        rows[0][1]: [
            rows[0][3][-16:]
        ],

        rows[1][1]: [
            ''.join(i + ' ' for i in rows[1][3].split()[-3:])
            .replace(')', '')
            .replace('(', '')
        ],

        rows[2][1]: [rows[2][3]],

        rows[3][1]: [rows[3][3]],

        rows[4][1]: [rows[4][3]],

        'Ano da Turma': [
            int(rows[4][3]) - int(rows[0][3][-5:-1]) + 1
        ]
    }

    return pd.DataFrame.from_dict(info_turma)


# =========================================================
# FUNÇÃO PRINCIPAL
# =========================================================

def processar_arquivo(arquivo_df, arquivo_upload):
    """
    Executa todo o processamento do arquivo sem salvar arquivos
    no disco, retornando os resultados em DataFrames.
    """

    # Extrai a legenda antes de preparar o DataFrame,
    # pois essa etapa remove as linhas da legenda.
    legenda = extrair_legenda(arquivo_df)

    # Prepara os dados da planilha
    dados = preparar_dataframe(arquivo_df)

    # Obtém os códigos das disciplinas
    lista_codigos = obter_codigos_disciplinas(dados)

    # Gera o DataFrame de notas
    notas = gerar_dataframe_notas(
        dados,
        lista_codigos,
        legenda
    )

    # Extrai as informações da turma
    info_turma_df = extrair_info_turma(arquivo_upload)

    return notas, info_turma_df