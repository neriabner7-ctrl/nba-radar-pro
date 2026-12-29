
import streamlit as st
import requests
import pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(
    page_title="NBA RADAR PRO",
    page_icon="🏀",
    layout="wide"
)

BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"

st.markdown("""
<style>
.stApp {background-color: #080d18; color: white;}
h1 {color: #55a1ff;}
h2, h3 {color: #ffffff;}
div[data-testid="stMetric"] {
    background: #141e30;
    padding: 12px;
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=60)
def buscar_jogos():
    url = f"{BASE}/scoreboard"
    resposta = requests.get(url, timeout=20)
    resposta.raise_for_status()
    return resposta.json()

@st.cache_data(ttl=45)
def buscar_resumo(event_id):
    url = f"{BASE}/summary?event={event_id}"
    resposta = requests.get(url, timeout=20)
    resposta.raise_for_status()
    return resposta.json()

def nome_time(team):
    return team.get("displayName", "Time")

def jogos_lista(data):
    jogos = []
    for evento in data.get("events", []):
        competicao = evento.get("competitions", [{}])[0]
        equipes = competicao.get("competitors", [])
        casa = next((x for x in equipes if x.get("homeAway") == "home"), {})
        fora = next((x for x in equipes if x.get("homeAway") == "away"), {})
        status = evento.get("status", {}).get("type", {})
        jogos.append({
            "id": evento.get("id"),
            "jogo": f"{nome_time(fora.get('team', {}))} x {nome_time(casa.get('team', {}))}",
            "visitante": fora,
            "mandante": casa,
            "status": status.get("shortDetail", status.get("description", "A definir")),
            "estado": status.get("state", "pre"),
            "placar_visitante": fora.get("score", "-"),
            "placar_mandante": casa.get("score", "-")
        })
    return jogos

st.title("🏀 NBA RADAR PRO")
st.caption("Central automática de jogos, estatísticas e desempenho da NBA")

agora = datetime.now(ZoneInfo("America/Sao_Paulo"))
st.write(f"📅 {agora.strftime('%d/%m/%Y')}  |  🕒 {agora.strftime('%H:%M')} — Horário de Brasília")

if st.button("🔄 Atualizar dados", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

try:
    dados = buscar_jogos()
    jogos = jogos_lista(dados)

    ao_vivo = [j for j in jogos if j["estado"] == "in"]
    finalizados = [j for j in jogos if j["estado"] == "post"]
    futuros = [j for j in jogos if j["estado"] == "pre"]

    a, b, c = st.columns(3)
    a.metric("Jogos ao vivo", len(ao_vivo))
    b.metric("Próximos jogos", len(futuros))
    c.metric("Finalizados", len(finalizados))

    st.divider()

    aba1, aba2, aba3 = st.tabs([
        "🔥 AO VIVO", "📅 JOGOS", "📊 ESTATÍSTICAS"
    ])

    with aba1:
        st.subheader("Partidas em andamento")
        if not ao_vivo:
            st.info("Nenhuma partida ao vivo neste momento.")
        for jogo in ao_vivo:
            with st.container(border=True):
                st.markdown(f"### {jogo['jogo']}")
                x, y, z = st.columns([2, 1, 2])
                x.metric("Visitante", jogo["placar_visitante"])
                y.markdown(f"**{jogo['status']}**")
                z.metric("Mandante", jogo["placar_mandante"])

    with aba2:
        st.subheader("Programação e resultados")
        filtro = st.selectbox(
            "Filtrar partidas",
            ["Todos", "Próximos", "Ao vivo", "Finalizados"]
        )
        lista = {
            "Todos": jogos,
            "Próximos": futuros,
            "Ao vivo": ao_vivo,
            "Finalizados": finalizados
        }[filtro]

        for jogo in lista:
            with st.container(border=True):
                st.markdown(f"**{jogo['jogo']}**")
                st.write(
                    f"{jogo['placar_visitante']} x "
                    f"{jogo['placar_mandante']}  |  {jogo['status']}"
                )

    with aba3:
        st.subheader("Estatísticas das partidas")
        if not jogos:
            st.info("Não há partidas disponíveis para consultar.")
        else:
            opcoes = {j["jogo"]: j["id"] for j in jogos}
            escolhido = st.selectbox("Escolha uma partida", list(opcoes))
            if st.button("Consultar estatísticas"):
                with st.spinner("Buscando dados da partida..."):
                    try:
                        resumo = buscar_resumo(opcoes[escolhido])
                        box = resumo.get("boxscore", {})
                        grupos = box.get("players", [])
                        tabelas = []

                        for grupo in grupos:
                            time = grupo.get("team", {}).get("displayName", "Time")
                            for categoria in grupo.get("statistics", []):
                                nomes = categoria.get("labels", [])
                                for atleta in categoria.get("athletes", []):
                                    valores = atleta.get("stats", [])
                                    linha = {
                                        "Time": time,
                                        "Jogador": atleta.get("athlete", {}).get("displayName", "Jogador")
                                    }
                                    linha.update(dict(zip(nomes, valores)))
                                    tabelas.append(linha)

                        if tabelas:
                            df = pd.DataFrame(tabelas)
                            st.dataframe(df, use_container_width=True, hide_index=True)
                        else:
                            st.info("As estatísticas ainda não estão disponíveis para esta partida.")
                    except Exception as erro:
                        st.error(f"Não foi possível carregar as estatísticas: {erro}")

    st.divider()
    st.caption("Fonte de placares e dados de partidas: ESPN API pública.")

except Exception as erro:
    st.error("Não foi possível carregar os jogos agora.")
    st.warning(f"Detalhes: {erro}")
    st.info("Verifique sua conexão e tente atualizar novamente.")

st.divider()
st.caption("NBA RADAR PRO | Projeto em desenvolvimento")
