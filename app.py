import streamlit as st

pages = {}
pages['Análises'] = [
    st.Page("analise_conselho.py", title='GIGA SIGAA', icon="🧭"),
    # st.Page("conselho.py", title='Conselho de classe', icon="📝"),
    # st.Page("analise.py", title='Análise de desempenho', icon='📊')
]
pg = st.navigation(pages)
pg.run()