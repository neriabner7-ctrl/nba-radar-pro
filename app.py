import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# NBA RADAR PRO — dados públicos ESPN. Odds só aparecem quando a fonte fornece.
st.set_page_config(page_title="NBA RADAR PRO", page_icon="🏀", layout="wide")
BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
TZ = ZoneInfo("America/Sao_Paulo")

st.markdown("""
<style>
.stApp{background:#080d18;color:#eef3ff}.block-container{padding-top:1.5rem;max-width:1450px}
section[data-testid="stSidebar"]{background:#101a2b}
div[data-testid="stMetric"]{background:#142238;border:1px solid #263b5b;padding:14px;border-radius:13px}
.radar{background:linear-gradient(120deg,#122644,#101827);padding:18px;border:1px solid #29476d;border-radius:16px}
.small{color:#a9bad3;font-size:13px}
</style>
""", unsafe_allow_html=True)

HEADERS = {"User-Agent": "Mozilla/5.0 NBA-Radar-Pro"}

def api(path, params=None):
    r = requests.get(f"{BASE}/{path.lstrip('/')}", params=params, headers=HEADERS, timeout=18)
    r.raise_for_status()
    return r.json()

@st.cache_data(ttl=90, show_spinner=False)
def scoreboard(date_key):
    return api("scoreboard", {"dates": date_key, "limit": 100})

@st.cache_data(ttl=60, show_spinner=False)
def game_summary(event_id):
    return api("summary", {"event": event_id})

@st.cache_data(ttl=1800, show_spinner=False)
def roster(team_id):
    return api(f"teams/{team_id}/roster")

@st.cache_data(ttl=900, show_spinner=False)
def athlete_log(athlete_id):
    return api(f"athletes/{athlete_id}/gamelog")

def team_info(c):
    t = c.get("team", {})
    return {"name":t.get("displayName","Time"), "abbr":t.get("abbreviation",""),
            "logo":t.get("logo"), "score":c.get("score","—"), "id":t.get("id")}

def parse_games(data):
    out=[]
    for ev in data.get("events",[]):
        comp=(ev.get("competitions") or [{}])[0]
        competitors=comp.get("competitors",[])
        home=next((x for x in competitors if x.get("homeAway")=="home"),{})
        away=next((x for x in competitors if x.get("homeAway")=="away"),{})
        status=ev.get("status",{}).get("type",{})
        out.append({"id":ev.get("id"),"name":ev.get("name", "Partida"),"home":team_info(home),
                    "away":team_info(away),"state":status.get("state","pre"),
                    "detail":status.get("shortDetail",status.get("description","A definir")),
                    "date":ev.get("date"),"odds":comp.get("odds",[])})
    return out

def team_badge(team, width=34):
    if team.get("logo"):
        st.image(team["logo"], width=width)
    st.markdown(f"**{team['name']}**")

def extract_boxscore(summary):
    rows=[]
    for group in summary.get("boxscore",{}).get("players",[]):
        team=group.get("team",{}).get("displayName","Time")
        for cat in group.get("statistics",[]):
            labels=cat.get("labels",[])
            for athlete in cat.get("athletes",[]):
                vals=athlete.get("stats",[])
                row={"Time":team,"Jogador":athlete.get("athlete",{}).get("displayName","—"),
                     "Titular":athlete.get("starter",False),"Status":athlete.get("active",True)}
                row.update(dict(zip(labels,vals)))
                rows.append(row)
    return pd.DataFrame(rows).drop_duplicates(subset=["Time","Jogador"]) if rows else pd.DataFrame()

def parse_log(data):
    # ESPN costuma disponibilizar eventos e linhas estatísticas no gamelog.
    names=[]
    for cat in data.get("labels",[]) or data.get("names",[]): names.append(cat)
    events=data.get("events",{})
    rows=[]
    if isinstance(events,dict):
        for eid, ev in events.items():
            stats=ev.get("stats",[]) if isinstance(ev,dict) else []
            row={"Data":ev.get("gameDate",ev.get("date","")),"Adversário":ev.get("opponent","—")}
            row.update(dict(zip(names,stats)))
            if len(row)>2: rows.append(row)
    for item in data.get("entries",[]):
        row={"Data":item.get("gameDate",item.get("date","")),"Adversário":item.get("opponent","—")}
        row.update(dict(zip(names,item.get("stats",[]))))
        if len(row)>2: rows.append(row)
    return pd.DataFrame(rows)

st.markdown('<div class="radar">', unsafe_allow_html=True)
st.title("🏀 NBA RADAR PRO")
st.caption("Central de jogos, desempenho individual e leitura estatística — horário de Brasília")
st.markdown('</div>', unsafe_allow_html=True)
now=datetime.now(TZ)

with st.sidebar:
    st.header("⚙️ Configurações")
    chosen_date=st.date_input("Data dos jogos", value=now.date())
    profile=st.selectbox("Perfil de análise",["Conservador","Moderado","Agressivo"])
    markets=st.multiselect("Mercados",["Pontos","Rebotes","Assistências","Bolas de três","PRA"],default=["Pontos","Rebotes","Assistências","Bolas de três"])
    min_hit=st.slider("Frequência mínima para destacar (%)",40,100,60,5)
    sample=st.radio("Janela de análise",["Últimos 5","Últimos 10","Últimos 15"],index=1,horizontal=True)
    st.caption("Atualização automática ao recarregar. Dados dependem da disponibilidade da fonte ESPN.")
    refresh=st.button("🔄 Atualizar agora",use_container_width=True)
if refresh:
    st.cache_data.clear(); st.rerun()

date_key=chosen_date.strftime("%Y%m%d")
try:
    games=parse_games(scoreboard(date_key))
except Exception as e:
    st.error("Não consegui consultar a programação agora. Tente atualizar em instantes.")
    st.caption(f"Detalhe técnico: {e}")
    st.stop()

live=[g for g in games if g["state"]=="in"]
upcoming=[g for g in games if g["state"]=="pre"]
finished=[g for g in games if g["state"]=="post"]
c1,c2,c3,c4=st.columns(4)
c1.metric("Partidas no dia",len(games)); c2.metric("🔴 Ao vivo",len(live)); c3.metric("Próximas",len(upcoming)); c4.metric("Finalizadas",len(finished))

tab_live,tab_games,tab_player,tab_method=st.tabs(["🔴 AO VIVO","📅 JOGOS E ODDS","📊 RADAR DE JOGADORES","ℹ️ COMO LER O RADAR"])

with tab_live:
    st.subheader("Partidas em andamento")
    if not live: st.info("Não há partidas ao vivo nesta data neste momento.")
    for g in live:
        with st.container(border=True):
            a,b,c=st.columns([3,2,3])
            with a: team_badge(g["away"])
            with b: st.markdown(f"### {g['away']['score']} : {g['home']['score']}"); st.caption(g["detail"])
            with c: team_badge(g["home"])
            if st.button("Ver estatísticas ao vivo",key=f"live_{g['id']}"):
                try:
                    df=extract_boxscore(game_summary(g["id"]))
                    if not df.empty: st.dataframe(df,use_container_width=True,hide_index=True)
                    else: st.info("Boxscore ainda não disponível.")
                except Exception as e: st.warning(f"Falha ao consultar boxscore: {e}")

with tab_games:
    st.subheader("Programação e resultados")
    filt=st.selectbox("Exibir",["Todos","Próximos","Ao vivo","Finalizados"])
    selected={"Todos":games,"Próximos":upcoming,"Ao vivo":live,"Finalizados":finished}[filt]
    if not selected: st.info("Nenhuma partida encontrada para o filtro escolhido.")
    for g in selected:
        with st.container(border=True):
            a,b,c=st.columns([3,2,3])
            with a: team_badge(g["away"]); st.write(g["away"]["score"])
            with b: st.markdown(f"**{g['detail']}**"); st.caption("Visitante × Mandante")
            with c: team_badge(g["home"]); st.write(g["home"]["score"])
            # As odds só são mostradas quando efetivamente retornadas pela fonte.
            odds=[]
            for item in g.get("odds",[]):
                provider=item.get("provider",{}).get("name","Casa")
                details=item.get("details") or item.get("overUnder")
                if details: odds.append(f"{provider}: {details}")
            if odds: st.caption("Odds disponíveis: " + " | ".join(odds))
            else: st.caption("Odds não fornecidas pela fonte pública para esta partida.")
            if st.button("Abrir boxscore",key=f"box_{g['id']}"):
                try:
                    df=extract_boxscore(game_summary(g["id"]))
                    if not df.empty: st.dataframe(df,use_container_width=True,hide_index=True)
                    else: st.info("Boxscore ainda não liberado. Normalmente aparece durante ou após a partida.")
                except Exception as e: st.warning(f"Não foi possível abrir o boxscore: {e}")

with tab_player:
    st.subheader("Busca de jogador e histórico")
    st.write("Escolha uma equipe para carregar o elenco disponível na fonte.")
    team_pool={}
    for g in games:
        for t in [g["home"],g["away"]]:
            if t.get("id"): team_pool[f"{t['name']} ({t['abbr']})"]=t["id"]
    if not team_pool:
        st.info("A programação dessa data não trouxe equipes para montar a lista. Tente outra data com jogos.")
    else:
        team_name=st.selectbox("Equipe",list(team_pool))
        try:
            rdata=roster(team_pool[team_name])
            athletes=rdata.get("athletes",[])
            if not athletes:
                for group in rdata.get("season",{}).get("athletes",[]): athletes.extend(group.get("athletes",[]))
            players={a.get("fullName",a.get("displayName","Jogador")):a.get("id") for a in athletes if a.get("id")}
            if not players: st.warning("A fonte não retornou o elenco desta equipe.")
            else:
                pname=st.selectbox("Jogador",list(players))
                pid=players[pname]
                try:
                    pdata=api(f"athletes/{pid}")
                    athlete=pdata.get("athlete",pdata)
                    p1,p2=st.columns([1,3])
                    with p1:
                        if athlete.get("headshot",{}).get("href"): st.image(athlete["headshot"]["href"],width=110)
                    with p2:
                        st.markdown(f"### {pname}")
                        st.caption(" | ".join(x for x in [athlete.get("position",{}).get("displayName"),athlete.get("team",{}).get("displayName")] if x))
                except Exception: pass
                if st.button("📈 Carregar últimos jogos",use_container_width=True):
                    with st.spinner("Consultando histórico do jogador..."):
                        try:
                            log=athlete_log(pid)
                            df=parse_log(log)
                            if df.empty:
                                st.info("O histórico individual não veio em formato legível nesta consulta. Consulte o boxscore das partidas para estatísticas confirmadas.")
                            else:
                                n={"Últimos 5":5,"Últimos 10":10,"Últimos 15":15}[sample]
                                df=df.head(n)
                                st.dataframe(df,use_container_width=True,hide_index=True)
                                st.caption("A tabela mostra apenas os campos retornados pela fonte. Linhas/mercados podem não estar disponíveis.")
                        except Exception as e: st.warning(f"Histórico indisponível para este jogador: {e}")
        except Exception as e: st.warning(f"Não consegui carregar o elenco: {e}")
    st.divider()
    st.markdown("#### Critérios de leitura")
    st.write(f"Perfil selecionado: **{profile}** · Mercados: **{', '.join(markets) if markets else 'nenhum selecionado'}** · Destaque a partir de **{min_hit}%**.")
    st.info("O filtro de frequência define seu critério de análise; ele não cria uma taxa de acerto. A frequência só deve ser exibida quando houver histórico suficiente e verificável.")

with tab_method:
    st.subheader("Transparência dos dados")
    st.markdown("""
- **Jogos, placares e boxscores:** consulta à API pública da ESPN.
- **Histórico individual:** depende do endpoint e dos dados que a ESPN disponibilizar para cada atleta.
- **Odds:** não existe garantia de cobertura na fonte pública; quando não houver cotação, o painel informa isso em vez de inventar números.
- **Titular/reserva:** o boxscore pode informar a condição de titular; antes da partida, escalações podem não estar confirmadas.
- **Confiança:** frequência passada não garante resultado futuro. Este painel não promete acertos nem recomenda apostar valores que você não possa perder.

Para odds completas e mercados de jogador, será necessário conectar futuramente um provedor licenciado de odds/estatísticas e configurar uma chave de API nos Secrets do Streamlit.
""")

st.divider()
st.caption(f"NBA RADAR PRO · Consulta: {now.strftime('%d/%m/%Y %H:%M:%S')} BRT · Fonte principal: ESPN")
