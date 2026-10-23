import streamlit as st

pages = {}
pages['Análises'] = [
    st.Page("conselho.py", title='Conselho de classe', icon="📝"),
    st.Page("analise.py", title='Análise de desempenho', icon='📊')
]
# # 1. Ainda não enviou o Excel
# if not st.session_state.get("upload_concluido", False):

#     pages["Upload de Arquivos"] = [
#         st.Page(
#             "upload.py",
#             title="Upload",
#             icon="📑"
#         )
#     ]

# # 2. Excel enviado, mas ainda não decidiu sobre as fotos
# elif not st.session_state.get("upload_fotos", False):

#     pages["Upload de Arquivos"] = [
#         st.Page(
#             "upload_fotos.py",
#             title="Upload de fotos",
#             icon="📷"
#         )
#     ]

# # 3. Excel enviado + fotos enviadas ou etapa pulada
# else:

#     pages["Análises"] = [
#         st.Page("turma.py", title="Turma", icon="📊"),
#         st.Page("individual.py", title="Individual", icon="👤"),
#         st.Page("evolucao.py", title="Evolução do aluno", icon="📈"),
#     ]

pg = st.navigation(pages)
pg.run()