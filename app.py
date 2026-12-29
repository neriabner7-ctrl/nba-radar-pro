import streamlit as st
import pandas as pd
import requests
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

st.set_page_config(page_title="NBA Radar Inteligente", page_icon="🏀", layout="wide")

ESPN_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
ESPN_NEWS = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/news"

@st.cache_data(ttl=300, show_spinner=False)
def get_json(url):
    response = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    response.raise_for_status()
    return response.json()

def load_games():
    data = get_json(ESPN_SCOREBOARD)
    rows = []
    for event in data.get("events", []):
        comp = (event.get("competitions") or [{}])[0]
        competitors = comp.get("competitors", [])
        home = next((x for x in competitors if x.get("homeAway") == "home"), {})
        away = next((x for x in competitors if x.get("homeAway") == "away"), {})
        status = event.get("status", {}).get("type", {})
        rows.append({
            "Jogo": f'{away.get("team", {}).get("displayName", "Visitante")} x {home.get("team", {}).get("displayName", "Mandante")}',
            "Data/hora": event.get("date", ""),
            "Status": status.get("shortDetail", status.get("description", "—")),
            "Visitante": away.get("team", {}).get("displayName", "—"),
            "Mandante": home.get("team", {}).get("displayName", "—"),
            "Placar": f'{away.get("score", "—")} - {home.get("score", "—")}',
            "ID": event.get("id", "")
        })
    return rows

def load_news():
    data = get_json(ESPN_NEWS)
    return data.get("articles", [])[:8]

st.title("🏀 NBA RADAR INTELIGENTE")
st.caption("Painel experimental de acompanhamento da NBA — dados de agenda e notícias carregados automaticamente.")

now_br = datetime.now(ZoneInfo("America/Sao_Paulo"))
c1, c2, c3 = st.columns(3)
c1.metric("Data", now_br.strftime("%d/%m/%Y"))
c2.metric("Horário de Brasília", now_br.strftime("%H:%M"))
c3.metric("Atualização", "A cada 5 minutos")

with st.sidebar:
    st.header("⚙️ Configurações")
    st.write("Os dados gerais são carregados automaticamente.")
    refresh = st.button("🔄 Atualizar agora", use_container_width=True)
    if refresh:
        st.cache_data.clear()
        st.rerun()
    st.divider()
    st.caption("Próxima etapa: conectar estatísticas detalhadas por atleta e linhas de mercado.")

tab1, tab2, tab3 = st.tabs(["📅 Jogos", "📰 Notícias", "🎯 Análise de oportunidades"])

with tab1:
    st.subheader("Jogos da NBA")
    try:
        games = load_games()
        if games:
            df = pd.DataFrame(games)
            st.dataframe(df[["Jogo", "Data/hora", "Status", "Placar"]], use_container_width=True, hide_index=True)
        else:
            st.info("A fonte não retornou jogos para a data consultada.")
    except Exception as e:
        st.error(f"Não foi possível carregar a agenda agora: {e}")
        st.caption("Confira sua conexão e tente atualizar novamente.")

with tab2:
    st.subheader("Últimas notícias")
    try:
        articles = load_news()
        if not articles:
            st.info("Nenhuma notícia disponível neste momento.")
        for article in articles:
            title = article.get("headline", "Notícia NBA")
            summary = article.get("description", "")
            link = article.get("links", {}).get("web", {}).get("href", "")
            st.markdown(f"**[{title}]({link})**" if link else f"**{title}**")
            if summary:
                st.write(summary)
            st.divider()
    except Exception as e:
        st.warning(f"Notícias indisponíveis no momento: {e}")

with tab3:
    st.subheader("Radar de oportunidades")
    st.warning("Esta primeira versão ainda não recomenda entradas. Ela prepara o painel; estatísticas individuais recentes, lesões confirmadas e linhas de casas precisam ser conectadas antes de calcular probabilidades com responsabilidade.")
    st.markdown("""
    **Módulos planejados**
    - Últimos 5, 10 e 15 jogos por atleta.
    - Médias e frequência de acerto por mercado.
    - Divisão casa/fora e confronto direto.
    - Minutos, titularidade, lesões e ausências.
    - Comparação entre projeção estatística e linha/odd informada.
    - Nota de confiança com justificativa e alerta de amostra pequena.
    """)
    st.info("Não existe aposta garantida. O radar deverá sinalizar 'sem oportunidade' quando os dados forem insuficientes ou a vantagem estimada não superar a margem de erro.")

st.divider()
st.caption("Fontes desta versão: ESPN pública (agenda e notícias). Dados sujeitos a atraso, disponibilidade e alterações da fonte.")
