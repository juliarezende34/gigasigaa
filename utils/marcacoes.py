"""
Marcações dos alunos (NAAPI / vulnerável) e relatos do conselho, guardadas
por arquivo de notas e compartilhadas entre as duas visões da página
(conselho de classe e análise de desempenho).

Por que existe: o Streamlit descarta o estado de um widget quando ele deixa
de ser desenhado. As caixas NAAPI / Vulnerável (tabela do conselho) e os
multiselects da análise só existem em uma das visões, então o que o usuário
marcou se perderia ao alternar. Aqui fica uma cópia que não depende dos
widgets: ela é atualizada pela visão em uso e usada para preencher a outra
quando o usuário volta.

Como as duas visões não ficam na tela ao mesmo tempo, os widgets da análise
recebem uma "versão" na chave. A versão sobe sempre que o widget ficou fora da
tela (ou a outra visão mudou uma marcação): ele é recriado com os valores
atuais da loja e nunca sobra um valor antigo escondido em st.session_state.

Uso na página: chamar nova_execucao() uma vez, no início do script (é ela que
permite saber se um widget foi desenhado na execução anterior).

Nomes são comparados sem espaços nas pontas e em maiúsculas.
"""

import streamlit as st

_LOJA = "_marcacoes_por_arquivo"


_EXEC = "_marcacoes_execucao"


def nova_execucao():
    """Chamar uma vez por execução, no início do script da página."""
    st.session_state[_EXEC] = st.session_state.get(_EXEC, 0) + 1


def _norm(nome):
    return str(nome).strip().upper()


def _mesmos(a, b):
    return {_norm(x) for x in a} == {_norm(x) for x in b}


def _entrada(id_arquivo):
    loja = st.session_state.setdefault(_LOJA, {})

    return loja.setdefault(
        id_arquivo,
        {
            "relatos": {},
            "naapi": [],
            "vulneraveis": [],
            # versão usada na chave do componente da tabela do conselho
            "v_conselho": 0,
            # versão usada na chave dos multiselects da análise
            "v_analise": 0,
            # última execução em que os multiselects foram desenhados
            "analise_visto": None,
        },
    )


def obter(id_arquivo):
    """
    Estado guardado de um arquivo (cópia):
    {"relatos": {nome: texto}, "naapi": [nomes], "vulneraveis": [nomes]}
    """
    e = _entrada(id_arquivo)

    return {
        "relatos": dict(e["relatos"]),
        "naapi": list(e["naapi"]),
        "vulneraveis": list(e["vulneraveis"]),
    }


# =============================================================================
# VISÃO DO CONSELHO (tabela com caixas de seleção)
# =============================================================================

def chave_conselho(id_arquivo):
    """Chave do componente da tabela do conselho para este arquivo."""
    return f"conselho_{id_arquivo}_{_entrada(id_arquivo)['v_conselho']}"


def sincronizar_conselho(id_arquivo):
    """
    Chamar ANTES de desenhar o panorama. Se a tabela do conselho já devolveu
    algo (o componente sempre devolve relatos, naapi e vulneraveis juntos),
    copia para a loja. Retorna o estado atual do arquivo.

    Um componente recém-criado (por exemplo, ao voltar da análise) ainda não
    devolveu nada: o estado guardado é mantido e o componente o recebe para
    restaurar a tela.
    """
    e = _entrada(id_arquivo)
    vivo = st.session_state.get(chave_conselho(id_arquivo))

    if isinstance(vivo, dict) and "naapi" in vivo:
        naapi = [str(n).strip() for n in (vivo.get("naapi") or [])]
        vulneraveis = [str(n).strip() for n in (vivo.get("vulneraveis") or [])]

        if not (
            _mesmos(naapi, e["naapi"])
            and _mesmos(vulneraveis, e["vulneraveis"])
        ):
            # os multiselects da análise precisam ser recriados
            e["v_analise"] += 1

        e["naapi"] = naapi
        e["vulneraveis"] = vulneraveis
        e["relatos"] = dict(vivo.get("relatos") or {})

    return obter(id_arquivo)


# =============================================================================
# VISÃO DA ANÁLISE (multiselects)
# =============================================================================

def multiselects(id_arquivo, chave, nomes):
    """
    Desenha os multiselects "assistidos pelo NAAPI" e "vulneráveis" da
    análise, ligados à loja. Retorna (naapi, vulneraveis): listas de nomes.

    id_arquivo : arquivo a que as marcações pertencem (file_id)
    chave      : prefixo único dos widgets desta turma
    nomes      : opções (nomes dos alunos)
    """
    e = _entrada(id_arquivo)
    opcoes = list(nomes)

    # Se os multiselects não foram desenhados na execução anterior (a página
    # estava em outra visão, por exemplo), o Streamlit já descartou o estado
    # deles: recria com os valores atuais da loja, em vez de reaproveitar o
    # padrão antigo guardado para esta chave.
    if _EXEC in st.session_state:
        agora = st.session_state[_EXEC]

        if e["analise_visto"] is not None and e["analise_visto"] != agora - 1:
            e["v_analise"] += 1

        e["analise_visto"] = agora

    versao = e["v_analise"]

    def padrao(guardados):
        normas = {_norm(n) for n in guardados}

        return [o for o in opcoes if _norm(o) in normas]

    campos = (
        ("Alunos assistidos pelo NAAPI:", "naapi"),
        ("Alunos vulneráveis:", "vulneraveis"),
    )

    colunas = st.columns(2)
    escolhas = {}

    for coluna, (rotulo, campo) in zip(colunas, campos):
        chave_widget = f"{campo}_{chave}_{versao}"
        chave_padrao = f"_padrao_{chave_widget}"

        # O padrão fica congelado por chave: se mudasse a cada execução, o
        # Streamlit trataria o widget como outro e o reiniciaria.
        if chave_padrao not in st.session_state:
            st.session_state[chave_padrao] = padrao(e[campo])

        with coluna:
            escolhas[campo] = st.multiselect(
                rotulo,
                opcoes,
                default=st.session_state[chave_padrao],
                key=chave_widget,
            )

    naapi = escolhas["naapi"]
    vulneraveis = escolhas["vulneraveis"]

    if not (
        _mesmos(naapi, e["naapi"]) and _mesmos(vulneraveis, e["vulneraveis"])
    ):
        # a tabela do conselho precisa ser recriada
        e["v_conselho"] += 1

    e["naapi"] = [str(n).strip() for n in naapi]
    e["vulneraveis"] = [str(n).strip() for n in vulneraveis]

    return naapi, vulneraveis