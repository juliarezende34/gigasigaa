import streamlit as st
import pandas as pd
import streamlit.components.v1 as components
from io import BytesIO
import base64

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    PageBreak,
    Image as RLImage
)
import os
import unicodedata
from PIL import Image
from reportlab.lib.units import mm
from xml.sax.saxutils import escape
from PyPDF2 import PdfMerger
from io import BytesIO
import re

# Componente bidirecional: mesma tabela HTML de antes, mas devolvendo ao
# Python o texto digitado em cada campo de relato.
_tabela_conselho = components.declare_component(
    "tabela_conselho",
    path=os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "componentes_frontend",
        "tabela_conselho",
    ),
)

# Componente genérico: mostra um HTML e devolve o data-clique do item clicado
_html_clicavel = components.declare_component(
    "html_clicavel",
    path=os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "componentes_frontend",
        "html_clicavel",
    ),
)


def normalizar_nome(nome):
    """Padroniza nomes para comparar alunos e arquivos de fotos."""
    nome = os.path.splitext(os.path.basename(nome))[0]
    nome = unicodedata.normalize("NFKD", nome)
    nome = "".join(
        caractere
        for caractere in nome
        if not unicodedata.combining(caractere)
    )
    return " ".join(nome.upper().split())


def obter_foto_aluno(nome_aluno):
    """Retorna a foto do aluno correspondente ao nome do arquivo."""
    fotos = st.session_state.get("fotos_dict", {})

    nome_procurado = normalizar_nome(nome_aluno)

    for nome_arquivo, foto in fotos.items():
        if normalizar_nome(nome_arquivo) == nome_procurado:
            foto.seek(0)
            return Image.open(foto)

    return None

def gerar_pdf_conselho(
    notas,
    alunos_classificados,
    info_turma,
    naapi=None,
    vulneraveis=None,
    tipo=None,
    data=None,
    responsavel="",
    fotos=None,
    relatos=None
):
    """
    Gera o PDF completo do conselho de classe.

    O PDF contém:
        - Cabeçalho do conselho;
        - Informações da turma;
        - Panorama da turma;
        - Lista dos alunos;
        - Status NAAPI/Vulnerável;
        - Notas por disciplina;
        - Síntese do desempenho;
        - Espaço para relatos, encaminhamentos e decisões.

    Parameters
    ----------
    notas : pd.DataFrame
        DataFrame com as notas dos alunos.

    alunos_classificados : pd.DataFrame
        DataFrame contendo a classificação dos alunos.

    info_turma : pd.DataFrame
        DataFrame com as informações da turma.

    naapi : list
        Lista dos alunos acompanhados pelo NAAPI.

    vulneraveis : list
        Lista dos alunos em situação de vulnerabilidade.

    tipo : str
        Tipo do conselho.

    data : date
        Data do conselho.

    responsavel : str
        Responsável pelo conselho.

    Returns
    -------
    bytes
        PDF em formato de bytes, pronto para ser usado
        no st.download_button().
    """

    # =========================================================
    # CONFIGURAÇÕES
    # =========================================================

    naapi = {
        str(nome).strip().upper()
        for nome in (naapi or [])
    }

    vulneraveis = {
        str(nome).strip().upper()
        for nome in (vulneraveis or [])
    }

    # Relatos digitados na tela: {nome do aluno: texto}
    relatos = {
        str(nome).strip().upper(): texto
        for nome, texto in (relatos or {}).items()
    }

    notas = notas.copy()
    alunos = alunos_classificados.copy()

    # ---------------------------------------------------------
    # Normalização
    # ---------------------------------------------------------

    notas["Nome do Aluno"] = (
        notas["Nome do Aluno"]
        .astype(str)
        .str.strip()
    )

    notas["Nota"] = pd.to_numeric(
        notas["Nota"],
        errors="coerce"
    )

    notas["Total Faltas"] = pd.to_numeric(
        notas["Total Faltas"],
        errors="coerce"
    )

    # =========================================================
    # MÁXIMO DE PONTOS
    # =========================================================

    maximos = {
        "1º bimestre - Máximo 20 pontos": 20,
        "2º bimestre - Máximo 30 pontos": 30,
        "3º bimestre - Máximo 20 pontos": 20,
        "4º bimestre - Máximo 30 pontos": 30,
        "Semestral: 1º + 2º - Máximo 50 pontos": 50,
        "Anual: 1º + 2º + 3º + 4º - Máximo 100 pontos": 100,
    }

    maximo_pontos = maximos.get(tipo, 100)

    # =========================================================
    # DISCIPLINAS
    # =========================================================

    disciplinas = list(
        notas["Disciplina"]
        .dropna()
        .drop_duplicates()
    )

    # =========================================================
    # ESTILOS
    # =========================================================

    styles = getSampleStyleSheet()

    estilo_titulo = ParagraphStyle(
        "TituloConselho",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=21,
        alignment=TA_CENTER,
        spaceAfter=8,
    )

    estilo_subtitulo = ParagraphStyle(
        "Subtitulo",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=11,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#555555"),
    )

    estilo_info = ParagraphStyle(
        "Info",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
    )

    estilo_celula = ParagraphStyle(
        "Celula",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=8,
        alignment=TA_CENTER,
    )

    estilo_celula_naapi = ParagraphStyle(
        "Celula naapi",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=8,
        alignment=TA_CENTER,
    )
    
    estilo_celula_esquerda = ParagraphStyle(
        "CelulaEsquerda",
        parent=estilo_celula,
        alignment=TA_LEFT,
    )

    estilo_nome = ParagraphStyle(
        "Nome",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=9,
        alignment=TA_CENTER,
    )

    estilo_sintese = ParagraphStyle(
        "Sintese",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        alignment=TA_LEFT,
    )

    estilo_relato = ParagraphStyle(
        "Relato",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        alignment=TA_LEFT,
        textColor=colors.HexColor("#222222"),
    )

    # =========================================================
    # CORES
    # =========================================================

    cor_cabecalho = colors.HexColor("#E8E8E8")
    cor_borda = colors.HexColor("#C8C8C8")

    cores_categoria = {
        "Adequado": colors.HexColor("#DDF2E3"),
        "Regular": colors.HexColor("#DCEAFF"),
        "Alerta": colors.HexColor("#FFE5A8"),
        "Atenção imediata": colors.HexColor("#FFB3B3"),
    }

    cores_texto_categoria = {
        "Adequado": colors.HexColor("#236238"),
        "Regular": colors.HexColor("#20588C"),
        "Alerta": colors.HexColor("#765B13"),
        "Atenção imediata": colors.HexColor("#842B2B"),
    }

    # =========================================================
    # FUNÇÕES AUXILIARES
    # =========================================================

    def obter_info(chave):
        """Obtém uma informação do DataFrame info_turma."""

        if info_turma is None or info_turma.empty:
            return ""

        if chave not in info_turma.columns:
            return ""

        valor = info_turma[chave].iloc[0]

        if pd.isna(valor):
            return ""

        return str(valor)

    def formatar_numero(valor):
        """Formata números sem casas desnecessárias."""

        if pd.isna(valor):
            return "—"

        valor = float(valor)

        if valor.is_integer():
            return str(int(valor))

        return f"{valor:.1f}"

    def obter_categoria(nome, aluno):
        """
        Obtém a categoria já calculada pela função do panorama.

        Também aplica a regra:
        Alerta + NAAPI/Vulnerável = Atenção imediata.
        """

        categoria = aluno.get(
            "Categoria",
            "Regular"
        )

        nome_normalizado = (
            str(nome)
            .strip()
            .upper()
        )

        if (
            categoria == "Alerta"
            and (
                nome_normalizado in naapi
                or nome_normalizado in vulneraveis
            )
        ):
            return "Atenção imediata"

        return categoria

    # =========================================================
    # PREPARAÇÃO DOS DADOS DOS ALUNOS
    # =========================================================

    alunos = alunos.sort_values(
        "Nome do Aluno",
        key=lambda coluna: coluna.astype(str).str.upper()
    ).reset_index(drop=True)

    # =========================================================
    # DOCUMENTO
    # =========================================================

    buffer = BytesIO()

    largura, altura = landscape(A3)

    doc = SimpleDocTemplate(
        buffer,
        pagesize=(largura, altura),
        rightMargin=10 * mm,
        leftMargin=10 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
        title="Conselho de Classe",
        author="GIGA SIGAA",
    )

    elementos = []

    # =========================================================
    # CABEÇALHO
    # =========================================================

    elementos.append(
        Paragraph(
            "CONSELHO DE CLASSE",
            estilo_titulo
        )
    )

    if tipo:
        elementos.append(
            Paragraph(
                str(tipo),
                estilo_subtitulo
            )
        )

    elementos.append(Spacer(1, 5 * mm))

    # =========================================================
    # INFORMAÇÕES DA TURMA
    # =========================================================

    curso = obter_info("Nível")
    turma = obter_info("Turma:")
    etapa = obter_info("Etapa:")
    periodo = obter_info("Período Letivo:")

    data_texto = ""

    if data:
        try:
            data_texto = data.strftime("%d/%m/%Y")
        except AttributeError:
            data_texto = str(data)

    info_data = [
        [
            Paragraph("<b>Curso</b><br/>" + curso, estilo_info),
            Paragraph("<b>Turma</b><br/>" + turma, estilo_info),
            Paragraph("<b>Etapa</b><br/>" + etapa, estilo_info),
            Paragraph("<b>Período letivo</b><br/>" + periodo, estilo_info),
            Paragraph("<b>Data</b><br/>" + data_texto, estilo_info),
            Paragraph("<b>Responsável</b><br/>" + str(responsavel), estilo_info),
        ]
    ]

    tabela_info = Table(
        info_data,
        colWidths=[
            35 * mm,
            30 * mm,
            30 * mm,
            35 * mm,
            25 * mm,
            45 * mm,
        ],
    )

    tabela_info.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F5F5F5")),
                ("BOX", (0, 0), (-1, -1), 0.6, cor_borda),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, cor_borda),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    elementos.append(tabela_info)

    elementos.append(Spacer(1, 6 * mm))

    # =========================================================
    # PANORAMA DA TURMA
    # =========================================================

    categorias = []

    for _, aluno in alunos.iterrows():

        nome = aluno["Nome do Aluno"]

        categorias.append(
            obter_categoria(nome, aluno)
        )

    contagem = pd.Series(categorias).value_counts()

    qtd_adequado = int(contagem.get("Adequado", 0))
    qtd_regular = int(contagem.get("Regular", 0))
    qtd_alerta = int(contagem.get("Alerta", 0))
    qtd_atencao = int(
        contagem.get("Atenção imediata", 0)
    )

    # Média de faltas
    faltas_por_aluno = (
        notas.groupby("Nome do Aluno")["Total Faltas"]
        .first()
    )

    media_faltas = faltas_por_aluno.mean()

    elementos.append(
        Paragraph(
            "<b>PANORAMA DA TURMA</b>",
            ParagraphStyle(
                "PanoramaTitulo",
                parent=styles["Normal"],
                fontName="Helvetica-Bold",
                fontSize=11,
                leading=13,
            )
        )
    )

    elementos.append(Spacer(1, 2 * mm))

    panorama_data = [
        [
            Paragraph(
                "<b>Desempenho adequado</b>",
                estilo_celula
            ),
            Paragraph(
                "<b>Regular</b>",
                estilo_celula
            ),
            Paragraph(
                "<b>Alerta</b>",
                estilo_celula
            ),
            Paragraph(
                "<b>Atenção imediata</b>",
                estilo_celula
            ),
            Paragraph(
                "<b>Média de faltas</b>",
                estilo_celula
            ),
        ],
        [
            str(qtd_adequado),
            str(qtd_regular),
            str(qtd_alerta),
            str(qtd_atencao),
            f"{media_faltas:.1f}" if pd.notna(media_faltas) else "—",
        ],
    ]

    tabela_panorama = Table(
        panorama_data,
        colWidths=[
            35 * mm,
            30 * mm,
            25 * mm,
            35 * mm,
            35 * mm,
        ],
    )

    tabela_panorama.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (0, -1),
                    cores_categoria["Adequado"],
                ),
                (
                    "BACKGROUND",
                    (1, 0),
                    (1, -1),
                    cores_categoria["Regular"],
                ),
                (
                    "BACKGROUND",
                    (2, 0),
                    (2, -1),
                    cores_categoria["Alerta"],
                ),
                (
                    "BACKGROUND",
                    (3, 0),
                    (3, -1),
                    cores_categoria["Atenção imediata"],
                ),
                (
                    "BACKGROUND",
                    (4, 0),
                    (4, -1),
                    colors.HexColor("#F5F5F5"),
                ),
                ("BOX", (0, 0), (-1, -1), 0.6, cor_borda),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, cor_borda),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, 1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    elementos.append(tabela_panorama)

    elementos.append(Spacer(1, 8 * mm))

    # =========================================================
    # TABELA PRINCIPAL
    # =========================================================

    # Cabeçalho
    cabecalho = [
        Paragraph("<b>Aluno</b>", estilo_celula),
        Paragraph(
            "<b class='naapi-header'>NAAPI /<br/>Vulnerável</b>",
            estilo_celula
        )
    ]

    for disciplina in disciplinas:

        # Divide o nome em linhas para caber
        nome_disciplina = str(disciplina)

        cabecalho.append(
            Paragraph(
                f"<b>{nome_disciplina}</b>",
                estilo_celula
            )
        )

    cabecalho.extend(
        [
            Paragraph(
                "<b>Síntese do<br/>desempenho</b>",
                estilo_celula
            ),
            Paragraph(
                "<b>Relatos dos docentes,<br/>"
                "encaminhamentos e decisões</b>",
                estilo_celula
            ),
        ]
    )

    tabela_dados = [cabecalho]

    # =========================================================
    # LARGURAS
    # =========================================================

    largura_util = (
        largura
        - doc.leftMargin
        - doc.rightMargin
    )

    largura_aluno = 55 * mm
    largura_status = 22 * mm
    largura_sintese = 45 * mm
    largura_relato = 65 * mm

    largura_restante = (
        largura_util
        - largura_aluno
        - largura_status
        - largura_sintese
        - largura_relato
    )

    largura_disciplina = (
        largura_restante / max(len(disciplinas), 1)
    )

    # Limita um pouco as disciplinas
    largura_disciplina = max(
        10 * mm,
        largura_disciplina
    )

    larguras = [
        largura_aluno,
        largura_status,
    ]

    larguras.extend(
        [largura_disciplina] * len(disciplinas)
    )

    larguras.extend(
        [
            largura_sintese,
            largura_relato,
        ]
    )

    # =========================================================
    # LINHAS
    # =========================================================

    for _, aluno in alunos.iterrows():

        nome = str(
            aluno["Nome do Aluno"]
        ).strip()

        nome_normalizado = nome.upper()

        # -----------------------------------------------------
        # Matrícula
        # -----------------------------------------------------

        matricula = ""

        if "Matricula" in aluno.index:
            matricula = str(
                aluno["Matricula"]
            )

        # -----------------------------------------------------
        # Faltas
        # -----------------------------------------------------

        faltas_aluno = notas[
            notas["Nome do Aluno"] == nome
        ]["Total Faltas"].dropna()

        if not faltas_aluno.empty:
            faltas = faltas_aluno.iloc[0]
        else:
            faltas = 0

        # -----------------------------------------------------
        # Status
        # -----------------------------------------------------

        status = []

        if nome_normalizado in naapi:
            status.append("NAAPI")

        if nome_normalizado in vulneraveis:
            status.append("Vulnerável")

        if status:
            status_texto = "<br/>".join(status)
        else:
            status_texto = "—"

        # -----------------------------------------------------
        # Categoria
        # -----------------------------------------------------

        categoria = obter_categoria(
            nome,
            aluno
        )

        # -----------------------------------------------------
        # Notas
        # -----------------------------------------------------

        dados_aluno = notas[
            notas["Nome do Aluno"] == nome
        ]

        notas_por_disciplina = (
            dados_aluno
            .drop_duplicates(
                subset=["Disciplina"]
            )
            .set_index("Disciplina")["Nota"]
            .to_dict()
        )

        fotos = fotos or {}

        fotos_por_nome = {
            normalizar_nome(nome_arquivo): foto
            for nome_arquivo, foto in fotos.items()
        }

        foto = fotos_por_nome.get(
            normalizar_nome(nome)
        )

        
        # -----------------------------------------------------
        # Foto do aluno para o PDF
        # -----------------------------------------------------

        if foto is not None:
            try:
                imagem_bytes = foto.getvalue()

                buffer_foto = BytesIO(imagem_bytes)
                buffer_foto.seek(0)

                foto_pdf = RLImage(
                    buffer_foto,
                    width=15 * mm,
                    height=18 * mm,
                )

            except Exception as erro:
                st.warning(
                    f"Não foi possível carregar a foto de {nome}: {erro}"
                )
                foto_pdf = Paragraph(
                    "Sem foto",
                    estilo_celula,
                )
        else:
            foto_pdf = Paragraph(
                "Sem foto",
                estilo_celula,
            )

        # -----------------------------------------------------
        # Informações do aluno
        # -----------------------------------------------------

        texto_aluno = (
            f"<b>{escape(str(nome))}</b><br/>"
            f"<font size='6'>"
            f"Matrícula: {escape(str(matricula))}<br/>"
            f"Total de faltas: {formatar_numero(faltas)}"
            f"</font>"
        )

        informacoes_aluno = Paragraph(
            texto_aluno,
            estilo_nome,
        )

        # Foto e informações lado a lado
        celula_aluno = Table(
            [[foto_pdf, informacoes_aluno]],
            colWidths=[
                17 * mm,
                largura_aluno - 17 * mm,
            ],
        )

        celula_aluno.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ])
        )

        # -----------------------------------------------------
        # Célula do aluno na tabela principal
        # -----------------------------------------------------

        linha = [
            celula_aluno,
            Paragraph(
                status_texto,
                estilo_celula,
            ),
        ]

        # -----------------------------------------------------
        # Células das disciplinas
        # -----------------------------------------------------

        for disciplina in disciplinas:

            nota = notas_por_disciplina.get(
                disciplina
            )

            if pd.isna(nota) if nota is not None else True:

                linha.append(
                    Paragraph(
                        "—",
                        estilo_celula
                    )
                )

            else:

                percentual = (
                    float(nota)
                    / maximo_pontos
                ) * 100

                linha.append(
                    Paragraph(
                        f"<b>{formatar_numero(nota)}</b>",
                        estilo_celula
                    )
                )

        abaixo_40, de_40_a_60, sem_nota = metricas_sintese(
            notas_por_disciplina,
            disciplinas,
            maximo_pontos
        )

        sintese_texto = (
            f"<b>{categoria}</b><br/><br/>"
            f"Disciplinas nota &lt; 40%: {abaixo_40}<br/>"
            f"Disciplinas 40% &lt;= nota &lt; 60%: {de_40_a_60}<br/>"
            f"Faltas: {formatar_numero(faltas)}<br/>"
            f"Disciplinas sem nota: {sem_nota}"
        )

        linha.append(
            Paragraph(
                sintese_texto,
                estilo_sintese
            )
        )

        # -----------------------------------------------------
        # Relato
        # -----------------------------------------------------

        texto_relato = str(
            relatos.get(nome_normalizado, "") or ""
        ).strip()

        if texto_relato:
            texto_relato = escape(texto_relato).replace(
                "\n", "<br/>"
            )
        else:
            texto_relato = " "

        linha.append(
            Paragraph(
                texto_relato,
                estilo_relato
            )
        )

        tabela_dados.append(linha)

    # =========================================================
    # CRIA TABELA
    # =========================================================

    tabela = Table(
        tabela_dados,
        colWidths=larguras,
        repeatRows=1,
        hAlign="LEFT",
    )

    # =========================================================
    # ESTILO DA TABELA
    # =========================================================

    estilo_tabela = [
        # Cabeçalho
        (
            "BACKGROUND",
            (0, 0),
            (-1, 0),
            cor_cabecalho,
        ),
        (
            "TEXTCOLOR",
            (0, 0),
            (-1, 0),
            colors.HexColor("#263746"),
        ),
        (
            "ALIGN",
            (0, 0),
            (-1, 0),
            "CENTER",
        ),
        (
            "VALIGN",
            (0, 0),
            (-1, 0),
            "MIDDLE",
        ),

        # Bordas
        (
            "GRID",
            (0, 0),
            (-1, -1),
            0.4,
            cor_borda,
        ),

        # Corpo
        (
            "VALIGN",
            (0, 1),
            (-1, -1),
            "MIDDLE",
        ),

        (
            "ALIGN",
            (1, 1),
            (-1, -1),
            "CENTER",
        ),

        # Espaçamento
        (
            "LEFTPADDING",
            (0, 0),
            (-1, -1),
            3,
        ),
        (
            "RIGHTPADDING",
            (0, 0),
            (-1, -1),
            3,
        ),
        (
            "TOPPADDING",
            (0, 0),
            (-1, -1),
            5,
        ),
        (
            "BOTTOMPADDING",
            (0, 0),
            (-1, -1),
            5,
        ),
    ]

    # =========================================================
    # CORES DAS NOTAS E CATEGORIAS
    # =========================================================

    for linha_idx in range(1, len(tabela_dados)):

        aluno = alunos.iloc[linha_idx - 1]

        nome = str(
            aluno["Nome do Aluno"]
        ).strip()

        dados_aluno = notas[
            notas["Nome do Aluno"] == nome
        ]

        # -----------------------------------------------------
        # Notas
        # -----------------------------------------------------

        for disciplina_idx, disciplina in enumerate(
            disciplinas
        ):

            coluna = 2 + disciplina_idx

            nota_series = dados_aluno[
                dados_aluno["Disciplina"] == disciplina
            ]["Nota"]

            if nota_series.empty:
                continue

            nota = nota_series.iloc[0]

            if pd.isna(nota):
                continue

            percentual = (
                float(nota)
                / maximo_pontos
            ) * 100

            if percentual <= 40:

                estilo_tabela.append(
                    (
                        "BACKGROUND",
                        (coluna, linha_idx),
                        (coluna, linha_idx),
                        colors.HexColor("#FFB3B3"),
                    )
                )

            elif percentual < 60:

                estilo_tabela.append(
                    (
                        "BACKGROUND",
                        (coluna, linha_idx),
                        (coluna, linha_idx),
                        colors.HexColor("#FFE5A8"),
                    )
                )

        # -----------------------------------------------------
        # Status
        # -----------------------------------------------------

        nome_normalizado = nome.upper()

        if (
            nome_normalizado in naapi
            or nome_normalizado in vulneraveis
        ):

            estilo_tabela.append(
                (
                    "BACKGROUND",
                    (1, linha_idx),
                    (1, linha_idx),
                    colors.HexColor("#F1E8FF"),
                )
            )

        # -----------------------------------------------------
        # Categoria
        # -----------------------------------------------------

        categoria = obter_categoria(
            nome,
            aluno
        )

        cor_categoria = cores_categoria.get(
            categoria,
            colors.white
        )

        estilo_tabela.append(
            (
                "BACKGROUND",
                (
                    2 + len(disciplinas),
                    linha_idx
                ),
                (
                    2 + len(disciplinas),
                    linha_idx
                ),
                cor_categoria,
            )
        )

    tabela.setStyle(
        TableStyle(estilo_tabela)
    )

    elementos.append(tabela)

    # =========================================================
    # OBSERVAÇÕES FINAIS
    # =========================================================

    elementos.append(
        Spacer(1, 8 * mm)
    )

    elementos.append(
        Paragraph(
            "<b>Observações gerais / encaminhamentos:</b>",
            estilo_info
        )
    )

    elementos.append(
        Spacer(1, 3 * mm)
    )

    # Espaço para preenchimento manual
    observacoes = Table(
        [[""]],
        colWidths=[largura_util],
        rowHeights=[25 * mm],
    )

    observacoes.setStyle(
        TableStyle(
            [
                (
                    "BOX",
                    (0, 0),
                    (-1, -1),
                    0.6,
                    cor_borda,
                ),
            ]
        )
    )

    elementos.append(observacoes)

    # =========================================================
    # RODAPÉ
    # =========================================================

    def adicionar_rodape(canvas, doc):
        canvas.saveState()

        canvas.setFont(
            "Helvetica",
            7
        )

        canvas.setFillColor(
            colors.HexColor("#777777")
        )

        canvas.drawString(
            doc.leftMargin,
            6 * mm,
            "GIGA SIGAA — Conselho de Classe"
        )

        canvas.drawRightString(
            largura - doc.rightMargin,
            6 * mm,
            f"Página {doc.page}"
        )

        canvas.restoreState()

    # =========================================================
    # GERA PDF
    # =========================================================

    doc.build(
        elementos,
        onFirstPage=adicionar_rodape,
        onLaterPages=adicionar_rodape,
    )

    buffer.seek(0)

    return buffer.getvalue()

def mostrar_panorama_turma(
    notas,
    tipo,
    alunos_naapi=None,
    alunos_vulneraveis=None,
    chave_clique=None
):
    """
    Exibe o panorama da turma e classifica os alunos em quatro níveis,
    considerando notas e faltas.
    """

    alunos_naapi = {
        str(nome).strip().upper()
        for nome in (alunos_naapi or [])
    }

    alunos_vulneraveis = {
        str(nome).strip().upper()
        for nome in (alunos_vulneraveis or [])
    }

    # =========================================================
    # MÁXIMO DE PONTOS
    # =========================================================

    maximos = {
        '1º bimestre - Máximo 20 pontos': 20,
        '2º bimestre - Máximo 30 pontos': 30,
        '3º bimestre - Máximo 20 pontos': 20,
        '4º bimestre - Máximo 30 pontos': 30,
        'Semestral: 1º + 2º - Máximo 50 pontos': 50,
        'Anual: 1º + 2º + 3º + 4º - Máximo 100 pontos': 100
    }

    maximo_pontos = maximos[tipo]

    # =========================================================
    # PREPARAÇÃO DOS DADOS
    # =========================================================

    dados = notas.copy()

    dados["Nota"] = pd.to_numeric(
        dados["Nota"],
        errors="coerce"
    )

    dados["Total Faltas"] = pd.to_numeric(
        dados["Total Faltas"],
        errors="coerce"
    )

    dados = dados.dropna(subset=["Nota"])

    # Converte nota para percentual
    dados["Percentual"] = (
        dados["Nota"] / maximo_pontos
    ) * 100

    # =========================================================
    # FALTAS DA TURMA
    # =========================================================

    faltas_alunos = (
        dados
        .groupby(
            ["Matricula", "Nome do Aluno"],
            as_index=False
        )
        .agg(
            Total_Faltas=("Total Faltas", "first")
        )
    )

    media_faltas_turma = (
        faltas_alunos["Total_Faltas"].mean()
    )

    # =========================================================
    # RESUMO POR ALUNO
    # =========================================================

    alunos = (
        dados
        .groupby(
            ["Matricula", "Nome do Aluno"],
            as_index=False
        )
        .agg(
            Media_Geral=("Percentual", "mean"),

            Disciplinas_Abaixo_60=(
                "Percentual",
                lambda x: (x < 60).sum()
            ),

            Disciplinas_Ate_40=(
                "Percentual",
                lambda x: (x <= 40).sum()
            ),

            Total_Faltas=(
                "Total Faltas",
                "first"
            )
        )
    )

    alunos = alunos.sort_values("Nome do Aluno").reset_index(drop=True)

    # =========================================================
    # CLASSIFICAÇÃO
    # =========================================================

    def classificar_aluno(aluno):

        media = aluno["Media_Geral"]
        disciplinas_abaixo_60 = aluno["Disciplinas_Abaixo_60"]
        disciplinas_ate_40 = aluno["Disciplinas_Ate_40"]
        faltas = aluno["Total_Faltas"]

        # -----------------------------------------------------
        # NÍVEL 4
        # -----------------------------------------------------

        if (
            disciplinas_ate_40 >= 1
            or media < 40
            or disciplinas_abaixo_60 >= 3
            or (
                faltas >= 10
                and faltas >= 2 * media_faltas_turma
            )
        ):
            return "Atenção imediata"

        # -----------------------------------------------------
        # NÍVEL 3
        # -----------------------------------------------------

        if (
            disciplinas_abaixo_60 >= 2
            or (
                40 <= media <= 50
            )
            or (
                faltas >= 5
                and faltas >= 1.5 * media_faltas_turma
            )
            or (
                disciplinas_abaixo_60 >= 1
                and faltas > media_faltas_turma
            )
        ):
            return "Alerta"

        # -----------------------------------------------------
        # NÍVEL 2
        # -----------------------------------------------------

        if (
            disciplinas_abaixo_60 == 1
            or media < 80
        ):
            return "Regular"

        # -----------------------------------------------------
        # NÍVEL 1
        # -----------------------------------------------------

        return "Adequado"

    alunos["Categoria"] = alunos.apply(
        classificar_aluno,
        axis=1
    )

        # =========================================================
    # AGRAVAMENTO POR NAAPI OU VULNERABILIDADE
    # =========================================================

    alunos["Categoria"] = alunos.apply(
        lambda aluno: (
            "Atenção imediata"
            if (
                aluno["Categoria"] == "Alerta"
                and (
                    str(aluno["Nome do Aluno"]).strip().upper()
                    in alunos_naapi
                    or
                    str(aluno["Nome do Aluno"]).strip().upper()
                    in alunos_vulneraveis
                )
            )
            else aluno["Categoria"]
        ),
        axis=1
    )

    # =========================================================
    # CORES
    # =========================================================

    cores = {
        "Adequado": "#DDF2E3",
        "Regular": "#DCEAFF",
        "Alerta": "#FFE5A8",
        "Atenção imediata": "#FFB3B3"
    }

    cores_texto = {
        "Adequado": "#236238",
        "Regular": "#20588C",
        "Alerta": "#765B13",
        "Atenção imediata": "#842B2B"
    }

    # =========================================================
    # LEGENDA
    # =========================================================

    legenda_html = ""

    for categoria in [
        "Adequado",
        "Regular",
        "Alerta",
        "Atenção imediata"
    ]:

        legenda_html += f"""
        <div class="legenda-item">
            <span
                class="legenda-cor"
                style="background-color: {cores[categoria]};"
            ></span>
            <span>{categoria}</span>
        </div>
        """

    # =========================================================
    # CARDS DOS ALUNOS
    # =========================================================

    alunos_html = ""

    for _, aluno in alunos.iterrows():

        nome = str(aluno["Nome do Aluno"]).strip()
        categoria = aluno["Categoria"]

        partes = nome.split()

        if len(partes) >= 2:
            nome_exibicao = (
                f"{partes[0]} {partes[-1][0]}."
            )
        else:
            nome_exibicao = nome

        # Informações que aparecerão ao passar o mouse
        tooltip = (
            f"{nome}\n"
            f"Média: {aluno['Media_Geral']:.1f}%\n"
            f"Faltas: {aluno['Total_Faltas']}\n"
            f"Categoria: {categoria}"
        )

        # Escapa caracteres HTML básicos
        tooltip = (
            tooltip
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("\n", "&#10;")
        )

        matricula_attr = escape(
            str(aluno["Matricula"]).strip(),
            {'"': "&quot;"}
        )

        alunos_html += f"""
        <div
            class="aluno-card"
            data-clique="{matricula_attr}"
            title="{tooltip}"
            style="
                background-color: {cores[categoria]};
                color: {cores_texto[categoria]};
            "
        >
            {nome_exibicao.upper()}
        </div>
        """

    # =========================================================
    # CONTAGEM
    # =========================================================

    contagem = alunos["Categoria"].value_counts()

    adequado = contagem.get("Adequado", 0)
    regular = contagem.get("Regular", 0)
    alerta = contagem.get("Alerta", 0)
    atencao = contagem.get("Atenção imediata", 0)

    # =========================================================
    # HTML
    # =========================================================

    cursor = "pointer" if chave_clique else "default"

    html = f"""
    <!DOCTYPE html>

    <html>

    <head>

        <style>

            * {{
                box-sizing: border-box;
            }}

            body {{
                margin: 0;
                font-family: Arial, sans-serif;
                background: transparent;
            }}

            .panorama {{
                border: 1px solid #D9D9D9;
                border-radius: 10px;
                padding: 20px;
                background-color: white;
            }}

            .panorama-header {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 20px;
                margin-bottom: 18px;
            }}

            .panorama-title {{
                font-size: 22px;
                font-weight: 700;
                color: #263746;
            }}

            .legenda {{
                display: flex;
                align-items: center;
                justify-content: flex-end;
                gap: 18px;
                flex-wrap: wrap;
                font-size: 13px;
                color: #444;
            }}

            .legenda-item {{
                display: flex;
                align-items: center;
                gap: 6px;
            }}

            .legenda-cor {{
                width: 18px;
                height: 18px;
                border-radius: 5px;
                display: inline-block;
            }}

            .alunos-grid {{
                display: grid;
                grid-template-columns: repeat(10, 1fr);
                gap: 7px;
            }}

            .aluno-card {{
                min-height: 42px;
                border-radius: 7px;

                display: flex;
                justify-content: center;
                align-items: center;

                text-align: center;

                font-size: 10px;
                font-weight: 700;

                padding: 5px;

                cursor: {cursor};

                transition: transform 0.15s ease;
            }}

            .aluno-card:hover {{
                transform: scale(1.04);
            }}

            .panorama-footer {{
                margin-top: 15px;
                font-size: 15px;
                color: #555;
            }}

            @media (max-width: 1100px) {{
                .alunos-grid {{
                    grid-template-columns: repeat(8, 1fr);
                }}
            }}

            @media (max-width: 800px) {{
                .alunos-grid {{
                    grid-template-columns: repeat(5, 1fr);
                }}
            }}

            @media (max-width: 600px) {{

                .panorama-header {{
                    flex-direction: column;
                    align-items: flex-start;
                }}

                .legenda {{
                    justify-content: flex-start;
                }}

                .alunos-grid {{
                    grid-template-columns: repeat(3, 1fr);
                }}

            }}

        </style>

    </head>

    <body>

        <div class="panorama">

            <div class="panorama-header">

                <div class="panorama-title">
                    Panorama da turma
                </div>

                <div class="legenda">
                    {legenda_html}
                </div>

            </div>

            <div class="alunos-grid">
                {alunos_html}
            </div>

            <div class="panorama-footer">

                Média de faltas da turma:
                <b>{media_faltas_turma:.1f}</b>

                · Adequado:
                <b>{adequado}</b>

                · Regular:
                <b>{regular}</b>

                · Alerta:
                <b>{alerta}</b>

                · Atenção imediata:
                <b>{atencao}</b>

            </div>

        </div>

    </body>

    </html>
    """

    # =========================================================
    # RENDERIZAÇÃO
    # =========================================================

    altura = max(
        250,
        170 + ((len(alunos) + 9) // 10) * 50
    )

    if chave_clique:
        # Versão clicável: o clique chega ao Python em st.session_state[chave_clique]
        css = "".join(re.findall(r"<style>(.*?)</style>", html, re.S))
        corpo = re.search(r"<body>(.*)</body>", html, re.S).group(1)

        _html_clicavel(
            html=corpo,
            css=css,
            altura=altura,
            key=chave_clique,
            default=None,
        )
    else:
        components.html(
            html,
            height=altura,
            scrolling=False
        )

    return alunos

def estado_conselho(key):
    """
    Lê o que a tabela do conselho já devolveu ao Python: relatos digitados e
    caixas NAAPI / Vulnerável marcadas.

    Pode ser chamada ANTES de desenhar o panorama: o valor do componente já
    está em st.session_state no início de cada execução. Assim o panorama e a
    tabela refletem a marcação mais recente na mesma execução.

    Retorna {"relatos": {nome: texto}, "naapi": [nomes], "vulneraveis": [nomes]}
    """
    estado = st.session_state.get(key)

    if not isinstance(estado, dict):
        estado = {}

    return {
        "relatos": dict(estado.get("relatos") or {}),
        "naapi": list(estado.get("naapi") or []),
        "vulneraveis": list(estado.get("vulneraveis") or []),
    }


def metricas_sintese(notas_do_aluno, disciplinas, maximo_pontos):
    """
    Conta as disciplinas de um aluno por situação da nota. Usada na tabela
    da tela e no PDF, para os dois mostrarem os mesmos números.

    notas_do_aluno : dict {disciplina: nota}; nota vazia/NaN ou disciplina
                     ausente = sem nota
    disciplinas    : todas as disciplinas da turma
    maximo_pontos  : nota máxima do período (os percentuais são sobre ela)

    Retorna (abaixo_40, de_40_a_60, sem_nota):
        abaixo_40  -> nota < 40%
        de_40_a_60 -> 40% <= nota < 60%
        sem_nota   -> campo vazio
    """
    abaixo_40 = 0
    de_40_a_60 = 0
    sem_nota = 0

    for disciplina in disciplinas:
        nota = notas_do_aluno.get(disciplina)

        if nota is None or pd.isna(nota):
            sem_nota += 1
            continue

        percentual = float(nota) / maximo_pontos * 100

        if percentual < 40:
            abaixo_40 += 1
        elif percentual < 60:
            de_40_a_60 += 1

    return abaixo_40, de_40_a_60, sem_nota


def mostrar_lista_conselho(
    notas,
    alunos_classificados,
    naapi=None,
    vulneraveis=None,
    fotos=None,
    tipo=None,
    key=None,
    valores_iniciais=None
):
    """
    Exibe a lista de alunos para o conselho de classe.
    Retorna um dict {nome do aluno: texto do relato}.

    A coluna NAAPI / Vulnerável tem uma caixa de seleção para cada situação.
    O que o usuário marca volta ao Python junto com os relatos; use
    estado_conselho(key) para ler as marcações (lista de nomes).

    Parâmetros
    ----------
    notas : pd.DataFrame
        DataFrame com as notas dos alunos.

    alunos_classificados : pd.DataFrame
        DataFrame retornado pela função mostrar_panorama_turma(),
        contendo a classificação de cada aluno.

    naapi : list, opcional
        Alunos marcados como acompanhados pelo NAAPI (caixas já marcadas).

    vulneraveis : list, opcional
        Alunos marcados como em situação de vulnerabilidade.

    fotos : dict, opcional
        Dicionário contendo as fotos dos alunos.

    tipo : str, opcional
        Tipo do conselho selecionado.

    key : str, opcional
        Chave do componente (a mesma passada a estado_conselho).

    valores_iniciais : dict, opcional
        {"relatos": ..., "naapi": ..., "vulneraveis": ...} com o que a tabela
        deve mostrar ao ser criada. Usado quando o estado vem de uma loja
        externa (utils/marcacoes.py); sem ele, vale o último valor devolvido
        pelo próprio componente.
    """

    naapi = {
        str(nome).strip().upper()
        for nome in (naapi or [])
    }

    vulneraveis = {
        str(nome).strip().upper()
        for nome in (vulneraveis or [])
    }
    fotos = fotos or {}

    fotos_por_nome = {
        normalizar_nome(nome_arquivo): foto
        for nome_arquivo, foto in fotos.items()
    }

    dados = notas.copy()

    # =========================================================
    # MÁXIMO DE PONTOS
    # =========================================================

    maximos = {
        '1º bimestre - Máximo 20 pontos': 20,
        '2º bimestre - Máximo 30 pontos': 30,
        '3º bimestre - Máximo 20 pontos': 20,
        '4º bimestre - Máximo 30 pontos': 30,
        'Semestral: 1º + 2º - Máximo 50 pontos': 50,
        'Anual: 1º + 2º + 3º + 4º - Máximo 100 pontos': 100
    }

    maximo_pontos = maximos.get(tipo, 100)

    # =========================================================
    # CONVERSÃO DAS NOTAS
    # =========================================================

    dados["Nota"] = pd.to_numeric(
        dados["Nota"],
        errors="coerce"
    )

    dados["Total Faltas"] = pd.to_numeric(
        dados["Total Faltas"],
        errors="coerce"
    )

    dados["Percentual"] = (
        dados["Nota"] / maximo_pontos
    ) * 100

    # =========================================================
    # ORDEM DOS ALUNOS
    # =========================================================

    alunos = alunos_classificados.copy()

    alunos = alunos.sort_values(
        "Nome do Aluno",
        key=lambda coluna: coluna.str.upper()
    ).reset_index(drop=True)

    # =========================================================
    # CORES
    # =========================================================

    cores_categoria = {
        "Adequado": "#DDF2E3",
        "Regular": "#DCEAFF",
        "Alerta": "#FFE5A8",
        "Atenção imediata": "#FFB3B3"
    }

    cores_texto = {
        "Adequado": "#236238",
        "Regular": "#20588C",
        "Alerta": "#765B13",
        "Atenção imediata": "#842B2B"
    }

    # =========================================================
    # DISCIPLINAS
    # =========================================================

    disciplinas = list(
        dados["Disciplina"]
        .dropna()
        .drop_duplicates()
    )

    # Mantém a ordem em que aparecem no arquivo
    disciplinas = [
        disciplina
        for disciplina in disciplinas
        if disciplina
    ]

    # =========================================================
    # TABELA DE NOTAS
    # =========================================================

    tabela_notas = dados.pivot_table(
        index=[
            "Matricula",
            "Nome do Aluno"
        ],
        columns="Disciplina",
        values="Nota",
        aggfunc="first"
    ).reset_index()

    # =========================================================
    # CABEÇALHO
    # =========================================================

    cabecalho_disciplinas = ""

    for disciplina in disciplinas:

        cabecalho_disciplinas += f"""
        <th class="disciplina-header">
            {disciplina}
        </th>
        """

    # =========================================================
    # LINHAS DOS ALUNOS
    # =========================================================

    linhas = ""

    for _, aluno in alunos.iterrows():

        nome = str(
            aluno["Nome do Aluno"]
        ).strip()

        nome_comparacao = nome.upper()

        nome_attr = escape(nome, {'"': "&quot;"})

        matricula = str(
            aluno["Matricula"]
        ).strip()

        categoria = aluno["Categoria"]

        faltas = aluno["Total_Faltas"]

        # -----------------------------------------------------
        # NAAPI / VULNERÁVEL (caixas de seleção)
        # -----------------------------------------------------

        marcado_naapi = "checked" if nome_comparacao in naapi else ""
        marcado_vulneravel = (
            "checked" if nome_comparacao in vulneraveis else ""
        )

        status_html = f"""
        <label class="chk chk-rotulo-naapi">
            <input
                type="checkbox"
                class="chk-naapi"
                data-aluno="{nome_attr}"
                {marcado_naapi}
            >
            <span>NAAPI</span>
        </label>

        <label class="chk chk-rotulo-vulneravel">
            <input
                type="checkbox"
                class="chk-vulneravel"
                data-aluno="{nome_attr}"
                {marcado_vulneravel}
            >
            <span>Vulnerável</span>
        </label>
        """

        # -----------------------------------------------------
        # FOTO
        # -----------------------------------------------------

        foto_html = """
        <div class="sem-foto">
            Sem foto
        </div>
        """

        foto = fotos_por_nome.get(
            normalizar_nome(nome)
        )

        if foto is not None:
            try:
                imagem = foto.getvalue()

                imagem_base64 = base64.b64encode(
                    imagem
                ).decode("utf-8")

                extensao = os.path.splitext(foto.name)[1].lower()

                mime = {
                    ".png": "image/png",
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg"
                }.get(extensao, "image/png")

                foto_html = f"""
                <img
                    src="data:{mime};base64,{imagem_base64}"
                    class="foto-aluno"
                    alt="Foto de {nome}"
                >
                """

            except Exception as erro:
                st.warning(
                    f"Não foi possível carregar a foto de {nome}: {erro}"
                )

        # -----------------------------------------------------
        # INFORMAÇÕES DO ALUNO
        # -----------------------------------------------------

        aluno_html = f"""
        <td class="aluno-col">

            <div class="aluno-container">

                <div>
                    {foto_html}
                </div>

                <div class="dados-aluno">

                    <div class="nome-aluno">
                        {nome}
                    </div>

                    <div class="info-aluno">
                        Matrícula: {matricula}
                    </div>

                </div>

            </div>

        </td>
        """

        # -----------------------------------------------------
        # STATUS
        # -----------------------------------------------------

        status_coluna = f"""
        <td class="status-coluna">
            {status_html}
        </td>
        """

        # -----------------------------------------------------
        # NOTAS
        # -----------------------------------------------------

        notas_html = ""

        # {disciplina: nota} do aluno, usado também na síntese
        notas_do_aluno = {}

        aluno_notas = tabela_notas[
            tabela_notas["Matricula"].astype(str)
            == matricula
        ]

        if not aluno_notas.empty:

            aluno_notas = aluno_notas.iloc[0]

        for disciplina in disciplinas:

            nota = None

            if (
                not aluno_notas.empty
                and disciplina in aluno_notas.index
            ):
                nota = aluno_notas[disciplina]

            notas_do_aluno[disciplina] = nota

            if pd.isna(nota):

                notas_html += """
                <td class="nota nota-vazia">
                    —
                </td>
                """

            else:

                percentual = (
                    float(nota)
                    / maximo_pontos
                ) * 100

                if percentual <= 40:
                    classe = "nota-critica"

                elif percentual < 60:
                    classe = "nota-alerta"

                else:
                    classe = "nota-normal"

                # Mostra sem casas decimais se for inteiro
                if float(nota).is_integer():
                    nota_exibicao = int(nota)
                else:
                    nota_exibicao = round(
                        float(nota),
                        1
                    )

                notas_html += f"""
                <td class="nota {classe}">
                    {nota_exibicao}
                </td>
                """

        # -----------------------------------------------------
        # SÍNTESE
        # -----------------------------------------------------

        abaixo_40, de_40_a_60, sem_nota = metricas_sintese(
            notas_do_aluno,
            disciplinas,
            maximo_pontos
        )

        sintese = f"""
        <td class="sintese-col">

            <div
                class="categoria"
                style="
                    background-color:
                    {cores_categoria[categoria]};
                    color:
                    {cores_texto[categoria]};
                "
            >
                {categoria}
            </div>

            <ul>

                <li>
                    Disciplinas nota &lt; 40%:
                    <strong>{abaixo_40}</strong>
                </li>

                <li>
                    Disciplinas 40% &le; nota &lt; 60%:
                    <strong>{de_40_a_60}</strong>
                </li>

                <li>
                    Faltas: <strong>{faltas:g}</strong>
                </li>

                <li>
                    Disciplinas sem nota:
                    <strong>{sem_nota}</strong>
                </li>

            </ul>

        </td>
        """

        # -----------------------------------------------------
        # RELATO
        # -----------------------------------------------------

        relato = f"""
        <td class="relato-col">
            <textarea class="campo-relato" data-aluno="{nome_attr}"></textarea>
        </td>
        """

        # -----------------------------------------------------
        # LINHA COMPLETA
        # -----------------------------------------------------

        linhas += f"""
        <tr>

            {aluno_html}

            {status_coluna}

            {notas_html}

            {sintese}

            {relato}

        </tr>
        """

    # =========================================================
    # HTML COMPLETO
    # =========================================================

    html = f"""
    <!DOCTYPE html>

    <html>

    <head>

        <meta charset="UTF-8">

        <style>

            * {{
                box-sizing: border-box;
            }}

            body {{
                margin: 0;
                font-family: Arial, sans-serif;
                background: transparent;
                color: #263746;
            }}

            .tabela-container {{
                width: 100%;
                overflow-x: hidden;
                border: 1px solid #D0D0D0;
                border-radius: 8px;
            }}

            table {{
                border-collapse: collapse;
                width: 100%;
                table-layout: fixed;
            }}

            th,
            td {{
                border: 1px solid #CFCFCF;
            }}

            /* ==============================================
               CABEÇALHO
               ============================================== */

            th {{
                background-color: #E9E9E9;
                font-weight: 700;
                color: #263746;
            }}

            .aluno-header {{
                width: 14%;
                font-size: 17px;
                padding: 10px;
            }}

            .status-header {{
                width: 7%;
                font-size: 15px;
                padding: 10px;
            }}

            .disciplina-header {{
                /* sem largura fixa: as disciplinas dividem por igual o
                   espaço que sobra (como era quando a classe não era
                   aplicada) e a tabela nunca passa de 100% */
                height: 135px;
                writing-mode: vertical-rl;
                transform: rotate(180deg);
                text-align: center;
                vertical-align: middle;
                font-size: 11px;
                padding: 7px;
            }}

            .naapi-header {{
                width: 8%;
                height: 135px;
                writing-mode: vertical-rl;
                transform: rotate(180deg);
                text-align: center;
                vertical-align: middle;
                font-size: 15px;
                padding: 7px;
            }}

            .sintese-header {{
                width: 12%;
                font-size: 16px;
                padding: 10px;
            }}

            .relato-header {{
                width: 11%;
                font-size: 16px;
                padding: 10px;
            }}

            /* ==============================================
               ALUNO
               ============================================== */

            .aluno-col {{
                width: 14%;
                padding: 10px;
                vertical-align: middle;
                background-color: white;
            }}

            .aluno-container {{
                display: flex;
                align-items: center;
                gap: 12px;
            }}

            .foto-aluno {{
                width: 60px;
                height: 75px;
                object-fit: cover;
                border-radius: 4px;
            }}

            .sem-foto {{
                width: 60px;
                height: 75px;
                border: 1px dashed #BDBDBD;
                border-radius: 5px;
                display: flex;
                align-items: center;
                justify-content: center;
                text-align: center;
                color: #777;
                font-size: 9px;
            }}

            .dados-aluno {{
                flex: 1;
            }}

            .nome-aluno {{
                font-weight: 700;
                font-size: 12px;
                text-transform: uppercase;
                line-height: 1.15;
                margin-bottom: 10px;
            }}

            .info-aluno {{
                color: #555;
                font-size: 9px;
                line-height: 1.5;
            }}

            /* ==============================================
               NAAPI / VULNERÁVEL (caixas de seleção)
               ============================================== */

            .status-coluna {{
                width: 8%;
                text-align: left;
                vertical-align: middle;
                padding: 8px 6px;
                background-color: white;
            }}

            .chk {{
                display: flex;
                align-items: center;
                gap: 5px;
                margin: 6px 0;
                font-size: 11px;
                font-weight: 700;
                white-space: nowrap;
                cursor: pointer;
                user-select: none;
            }}

            .chk input {{
                width: 16px;
                height: 16px;
                margin: 0;
                flex: none;
                cursor: pointer;
            }}

            .chk-rotulo-naapi {{
                color: #56308A;
            }}

            .chk-rotulo-vulneravel {{
                color: #8A4B08;
            }}

            input.chk-naapi {{
                accent-color: #56308A;
            }}

            input.chk-vulneravel {{
                accent-color: #D9822B;
            }}

            /* ==============================================
               NOTAS
               ============================================== */

            .nota {{
                width: 4%;
                text-align: center;
                vertical-align: middle;
                font-size: 16px;
                font-weight: 700;
                height: 130px;
            }}

            .nota-normal {{
                background-color: white;
            }}

            .nota-alerta {{
                background-color: #FFE5A8;
            }}

            .nota-critica {{
                background-color: #FFB3B3;
            }}

            .nota-vazia {{
                color: #777;
                font-weight: 400;
            }}

            /* ==============================================
               SÍNTESE
               ============================================== */

            .sintese-col {{
                width: 12%;
                vertical-align: top;
                padding: 10px;
                background-color: white;
            }}

            .categoria {{
                display: inline-block;
                padding: 7px 10px;
                border-radius: 14px;
                font-size: 13px;
                font-weight: 700;
                margin-bottom: 5px;
            }}

            .sintese-col ul {{
                margin: 5px 0 0 18px;
                padding: 0;
            }}

            .sintese-col li {{
                margin-bottom: 5px;
                font-size: 13px;
                line-height: 1.3;
            }}

            /* ==============================================
               RELATO
               ============================================== */

            .relato-col {{
                width: 11%;
                height: 180px;
                vertical-align: top;
                padding: 10px;
                background-color: white;
            }}

            .campo-relato {{
                width: 100%;
                height: 155px;
            }}

            textarea.campo-relato {{
                resize: none;
                font-family: Arial, sans-serif;
                font-size: 13px;
                padding: 6px;
                border: 1px solid #D0D0D0;
                border-radius: 4px;
            }}

        </style>

    </head>

    <body>

        <div class="tabela-container">

            <table>

                <thead>

                    <tr>

                        <th class="aluno-header">
                            Aluno
                        </th>

                        <th class="naapi-header">
                            NAAPI /<br/>
                            Vulnerável
                        </th>

                        {cabecalho_disciplinas}

                        <th class="sintese-header">
                            Síntese do<br/>
                            desempenho
                        </th>

                        <th class="relato-header">
                            Relatos dos docentes,<br/>
                            encaminhamentos e decisões
                        </th>

                    </tr>

                </thead>

                <tbody>

                    {linhas}

                </tbody>

            </table>

        </div>

    </body>

    </html>
    """

    # =========================================================
    # ALTURA
    # =========================================================

    # Estimativa inicial: o componente mede a altura real da tabela e a
    # substitui (as linhas passam de 250 px por causa da síntese)
    altura = max(
        500,
        250 + len(alunos) * 200
    )

    # O componente precisa do CSS e do corpo separados
    css = re.search(r"<style>(.*?)</style>", html, re.S).group(1)
    corpo = re.search(r"<body>(.*)</body>", html, re.S).group(1)

    chave = key or "relatos_conselho"

    # O componente devolve {"relatos": ..., "naapi": ..., "vulneraveis": ...}
    estado = _tabela_conselho(
        html=corpo,
        css=css,
        altura=altura,
        valores=(
            valores_iniciais
            if valores_iniciais is not None
            else estado_conselho(chave)
        ),
        key=chave,
        default={},
    )

    if not isinstance(estado, dict):
        return {}

    return estado.get("relatos") or {}