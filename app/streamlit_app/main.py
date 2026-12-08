"""Interface Streamlit: exploração de partidas, resumo/narração com LLM, perfis, comparação e agente.

Executar (na raiz do projeto):  streamlit run app/streamlit_app/main.py
"""
import sys
from pathlib import Path

# Permite `from app...` quando o Streamlit é executado a partir da raiz do projeto.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app.core import data, llm, stats, summary  # noqa: E402
from app.streamlit_app.charts import (  # noqa: E402
    plot_compare_bars,
    plot_pass_map,
    plot_passes_vs_goals,
    plot_player_bar,
    plot_shot_map,
)

st.set_page_config(page_title="Soccer Analytics", page_icon="⚽", layout="wide",
                   initial_sidebar_state="expanded")

PERIODO_LABELS = {"Partida toda": "todos", "1º tempo": "1T", "2º tempo": "2T"}
KIND_LABELS = {"gol": "Gol", "gol_contra": "Gol contra", "cartao_amarelo": "Cartão amarelo",
               "cartao_vermelho": "Cartão vermelho", "substituicao": "Substituição"}


# --------------------------------------------------------------------------- #
# Cache (Streamlit) em volta das funções do núcleo
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner=False, ttl=60 * 60 * 24)
def cached_competitions() -> pd.DataFrame:
    return data.load_competitions()


@st.cache_data(show_spinner=False, ttl=60 * 60 * 24)
def cached_matches(competition_id: int, season_id: int) -> pd.DataFrame:
    return data.load_matches(competition_id, season_id)


@st.cache_data(show_spinner=False, ttl=60 * 60 * 24)
def cached_events(match_id: int) -> pd.DataFrame:
    return data.fetch_events(match_id)


def show_fig(fig):
    st.pyplot(fig)
    plt.close(fig)


# --------------------------------------------------------------------------- #
# Sidebar: seleção da partida (por competição ou por ID)
# --------------------------------------------------------------------------- #
st.sidebar.title("Filtros")
st.sidebar.caption("Dados públicos StatsBomb Open Data")
modo = st.sidebar.radio("Como escolher a partida?", ["Por competição", "Por ID da partida"])

match_id = None
if modo == "Por competição":
    with st.spinner("Carregando competições disponíveis..."):
        competitions = cached_competitions()
    comp_options = (
        competitions[["competition_id", "season_id", "competition_name", "season_name", "country_name"]]
        .drop_duplicates()
        .assign(label=lambda d: d["country_name"] + " - " + d["competition_name"]
                + " (" + d["season_name"] + ")")
        .sort_values("label")
    )
    selected_label = st.sidebar.selectbox("Competição / Temporada", comp_options["label"].tolist())
    sel = comp_options.loc[comp_options["label"] == selected_label].iloc[0]
    matches = cached_matches(int(sel["competition_id"]), int(sel["season_id"]))
    match_label = st.sidebar.selectbox("Partida", matches["label"].tolist())
    match_id = int(matches.loc[matches["label"] == match_label].iloc[0]["match_id"])
else:
    match_id = int(st.sidebar.number_input("ID da partida", min_value=1, value=3869685, step=1,
                                           help="Ex.: 3869685 = final da Copa do Mundo 2022"))

try:
    with st.spinner("Carregando eventos da partida..."):
        events = cached_events(match_id)
except data.MatchNotFoundError as exc:
    st.error(str(exc))
    st.stop()

score = stats.match_score(events)
home_team, away_team = score["home_team"], score["away_team"]
placar = f"{home_team} {score['home_score']} x {score['away_score']} {away_team}"

st.sidebar.divider()
st.sidebar.markdown(f"**Partida selecionada:**\n\n{placar}\n\nID: {match_id}")
if llm.llm_configured():
    st.sidebar.success("LLM (Groq) configurado")
else:
    st.sidebar.warning("GROQ_API_KEY ausente: resumo, narração e assistente desativados.")

st.title("Soccer Analytics")
st.caption("Explorando dados abertos do StatsBomb com Streamlit, StatsBombPy, mplsoccer e LLM.")

tabs = st.tabs(["Visão Geral", "Resumo e Narração", "Eventos", "Mapa de Passes", "Mapa de Chutes",
                "Análises", "Perfil do Jogador", "Comparar Jogadores", "Assistente IA"])
all_players = stats.list_players(events)

# --------------------------------------------------------------------------- #
# 0 — Visão geral
# --------------------------------------------------------------------------- #
with tabs[0]:
    st.markdown(f"### {placar}")
    if score["shootout"]:
        so = score["shootout"]
        st.caption(f"Pênaltis: {home_team} {so[home_team]} x {so[away_team]} {away_team}")
    b = stats.basic_match_stats(events)
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Gols", b["total_goals"])
    c2.metric("Chutes", b["total_shots"])
    c3.metric("Passes", b["total_passes"])
    c4.metric("Precisão de passe", f"{b['pass_accuracy']:.1f}%")
    c5.metric("Conversão de chute", f"{b['conversion_rate']:.1f}%")

    st.divider()
    table = stats.player_stats_table(events)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Top 5 — Passes**")
        st.dataframe(table.sort_values("passes", ascending=False).head(5)
                     [["jogador", "equipe", "passes", "passes_certos", "precisao_passe"]],
                     hide_index=True)
    with col2:
        st.markdown("**Top 5 — Finalizações**")
        st.dataframe(table.sort_values("finalizacoes", ascending=False).head(5)
                     [["jogador", "equipe", "finalizacoes", "gols", "xg"]], hide_index=True)

    st.markdown("**Eventos principais**")
    ke = pd.DataFrame(stats.key_events(events))
    if ke.empty:
        st.info("Sem eventos principais nesta partida.")
    else:
        ke["evento"] = ke["kind"].map(KIND_LABELS)
        st.dataframe(ke[["minute", "evento", "team", "player", "assist", "detail"]], hide_index=True)

# --------------------------------------------------------------------------- #
# 1 — Resumo e narração (LLM)
# --------------------------------------------------------------------------- #
with tabs[1]:
    st.subheader("Resumo da partida")
    if not llm.llm_configured():
        st.warning("Configure a GROQ_API_KEY no arquivo .env para usar o LLM.")
    skey = f"summary_{match_id}"
    if st.button("Gerar resumo", disabled=not llm.llm_configured()):
        with st.spinner("Gerando resumo..."):
            try:
                st.session_state[skey] = summary.summarize_match(events)["summary"]
            except llm.LLMError as exc:
                st.error(str(exc))
    if skey in st.session_state:
        st.success(st.session_state[skey])

    st.divider()
    st.subheader("Narração personalizada")
    estilo = st.radio("Estilo", list(summary.STYLES), horizontal=True,
                      format_func=lambda s: {"formal": "Formal", "humoristico": "Humorístico",
                                             "tecnico": "Técnico"}[s])
    nkey = f"narration_{match_id}_{estilo}"
    if st.button("Gerar narração", disabled=not llm.llm_configured()):
        with st.spinner("Narrando..."):
            try:
                st.session_state[nkey] = summary.narrate_match(events, estilo)
            except llm.LLMError as exc:
                st.error(str(exc))
    if nkey in st.session_state:
        st.write(st.session_state[nkey])

# --------------------------------------------------------------------------- #
# 2 — Eventos (filtros rápidos + filtros personalizados)
# --------------------------------------------------------------------------- #
with tabs[2]:
    st.subheader("Eventos da partida")
    preset = st.radio("Filtro rápido", ["Somente gols", "Somente cartões", "Substituições",
                                        "Personalizado"], horizontal=True)
    equipe_filtro = st.radio("Equipe", ["Ambas", home_team, away_team], horizontal=True)

    if preset != "Personalizado":
        kinds = {"Somente gols": {"gol", "gol_contra"},
                 "Somente cartões": {"cartao_amarelo", "cartao_vermelho"},
                 "Substituições": {"substituicao"}}[preset]
        ke_all = pd.DataFrame(stats.key_events(events))
        filtrado = ke_all[ke_all["kind"].isin(kinds)] if not ke_all.empty else ke_all
        if equipe_filtro != "Ambas" and not filtrado.empty:
            filtrado = filtrado[filtrado["team"] == equipe_filtro]
        mostrar = filtrado
    else:
        colf1, colf2 = st.columns(2)
        with colf1:
            tipo_evento = st.multiselect("Tipo de evento",
                                         sorted(events["type"].dropna().unique().tolist()),
                                         default=["Pass", "Shot"])
        with colf2:
            jogadores = st.multiselect("Jogador(es)", all_players)
        filtrado = events.copy()
        if tipo_evento:
            filtrado = filtrado[filtrado["type"].isin(tipo_evento)]
        if jogadores:
            filtrado = filtrado[filtrado["player"].isin(jogadores)]
        if equipe_filtro != "Ambas":
            filtrado = filtrado[filtrado["team"] == equipe_filtro]
        cols = [c for c in ["minute", "second", "team", "player", "type", "location",
                            "pass_outcome", "shot_outcome"] if c in filtrado.columns]
        mostrar = filtrado[cols]

    st.dataframe(mostrar, height=420)
    st.caption(f"{len(mostrar)} eventos encontrados.")
    st.download_button("Baixar eventos filtrados (CSV)", mostrar.to_csv(index=False).encode("utf-8"),
                       file_name=f"eventos_partida_{match_id}.csv", mime="text/csv")

# --------------------------------------------------------------------------- #
# 3 / 4 — Mapas
# --------------------------------------------------------------------------- #
with tabs[3]:
    st.subheader("Mapa de passes")
    jogadores_passe = sorted(events[events["type"] == "Pass"]["player"].dropna().unique().tolist())
    escolha = st.selectbox("Jogador (ou partida completa)", ["Partida completa"] + jogadores_passe)
    show_fig(plot_pass_map(events, None if escolha == "Partida completa" else escolha))
    st.caption("Setas verdes = passe certo · Setas vermelhas = passe errado")

with tabs[4]:
    st.subheader("Mapa de chutes (shot map)")
    equipe_chute = st.radio("Equipe", ["Ambas", home_team, away_team], horizontal=True, key="shot_team")
    show_fig(plot_shot_map(events, None if equipe_chute == "Ambas" else equipe_chute))
    st.caption("Tamanho do marcador proporcional ao xG · estrela = gol")

# --------------------------------------------------------------------------- #
# 5 — Análises (gráficos + tabela interativa)
# --------------------------------------------------------------------------- #
with tabs[5]:
    st.subheader("Estatísticas dos jogadores")
    c1, c2, c3 = st.columns(3)
    periodo_label = c1.radio("Período", list(PERIODO_LABELS), horizontal=True)
    equipe_a = c2.selectbox("Equipe", ["Ambas", home_team, away_team], key="analise_equipe")
    tabela = stats.player_stats_table(events, PERIODO_LABELS[periodo_label])
    if equipe_a != "Ambas":
        tabela = tabela[tabela["equipe"] == equipe_a]
    metricas = [c for c in tabela.columns if c not in ("jogador", "equipe")]
    metrica = c3.selectbox("Métrica do gráfico", metricas,
                           index=metricas.index("passes") if "passes" in metricas else 0)

    show_fig(plot_player_bar(tabela.sort_values(metrica, ascending=False), x=metrica, y="jogador",
                             title=f"Top 10 jogadores — {metrica} ({periodo_label})"))
    st.markdown("**Tabela interativa** (clique nos cabeçalhos para ordenar)")
    st.dataframe(tabela, hide_index=True)

    st.divider()
    st.subheader("Relação entre passes e gols")
    show_fig(plot_passes_vs_goals({home_team: events[events["team"] == home_team],
                                   away_team: events[events["team"] == away_team]}))

# --------------------------------------------------------------------------- #
# 6 — Perfil do jogador
# --------------------------------------------------------------------------- #
with tabs[6]:
    st.subheader("Perfil do jogador")
    jogador = st.selectbox("Jogador", all_players, key="perfil_jogador")
    p = stats.player_profile(events, jogador)
    st.markdown(f"### {p['jogador']} — {p['equipe']}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Minutos", p["minutos"])
    m2.metric("Passes", f"{p['passes_certos']}/{p['passes']}", f"{p['precisao_passe']}% de acerto")
    m3.metric("Finalizações", p["finalizacoes"], f"{p['finalizacoes_no_alvo']} no alvo")
    m4.metric("Desarmes", p["desarmes"])
    m5, m6, m7, m8 = st.columns(4)
    m5.metric("Gols", p["gols"])
    m6.metric("Assistências", p["assistencias"])
    m7.metric("xG", p["xg"])
    m8.metric("Cartões", f"{p['amarelos']} 🟨 / {p['vermelhos']} 🟥")
    with st.expander("Ver dados em JSON"):
        st.json(p)
    show_fig(plot_pass_map(events, p["jogador"]))

# --------------------------------------------------------------------------- #
# 7 — Comparar jogadores
# --------------------------------------------------------------------------- #
with tabs[7]:
    st.subheader("Comparar dois jogadores")
    ca, cb = st.columns(2)
    jogador_a = ca.selectbox("Jogador A", all_players, index=0, key="cmp_a")
    jogador_b = cb.selectbox("Jogador B", all_players, index=min(1, len(all_players) - 1), key="cmp_b")
    comp = stats.compare_players(events, jogador_a, jogador_b)
    st.dataframe(comp, hide_index=True)
    opcoes = [m for m in comp["metrica"] if m != "equipe"]
    escolhidas = st.multiselect("Métricas no gráfico", opcoes,
                                default=["passes", "finalizacoes", "desarmes", "gols", "assistencias"])
    if escolhidas:
        show_fig(plot_compare_bars(comp, escolhidas))

# --------------------------------------------------------------------------- #
# 8 — Assistente (agente ReAct)
# --------------------------------------------------------------------------- #
with tabs[8]:
    st.subheader("Pergunte sobre a partida")
    st.caption("Exemplos: «Quem deu mais passes na partida?» · «Qual jogador teve mais finalizações "
               "no primeiro tempo?» · «Compare Messi e Mbappé»")
    if not llm.llm_configured():
        st.warning("Configure a GROQ_API_KEY no arquivo .env para usar o assistente.")
    else:
        hkey, akey = f"chat_{match_id}", f"agent_{match_id}"
        history = st.session_state.setdefault(hkey, [])
        # Container das mensagens ANTES do chat_input: assim a barra fica sempre logo abaixo da última mensagem.
        mensagens = st.container()
        with mensagens:
            for role, content in history:
                with st.chat_message(role):
                    st.markdown(content)
        pergunta = st.chat_input("Digite sua pergunta")
        if pergunta:
            from app.streamlit_app.agent import ask_agent, build_agent  # import tardio: pesado

            with mensagens:
                with st.chat_message("user"):
                    st.markdown(pergunta)
                with st.chat_message("assistant"):
                    with st.spinner("Pensando..."):
                        try:
                            if akey not in st.session_state:
                                st.session_state[akey] = build_agent(events)
                            resposta, passos = ask_agent(st.session_state[akey], pergunta, history)
                        except Exception as exc:  # erro de rede/chave/limite do Groq
                            resposta, passos = f"Erro ao consultar o agente: {exc}", []
                    st.markdown(resposta)
                    if passos:
                        with st.expander("Ferramentas usadas pelo agente"):
                            st.code("\n".join(passos))
            history.append(("user", pergunta))
            history.append(("assistant", resposta))

st.divider()
st.caption("Fonte dos dados: StatsBomb Open Data · Projeto acadêmico com Streamlit, statsbombpy, "
           "mplsoccer, FastAPI e LangChain.")
