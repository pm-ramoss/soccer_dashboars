# ⚽ Soccer Analytics — FastAPI + LLM e Streamlit + LangChain

Aplicação de análise de partidas de futebol com os **dados abertos do StatsBomb**
(`statsbombpy`). O mesmo núcleo de análise é exposto de duas formas **independentes**:

| Versão | Tecnologia | O que oferece |
|---|---|---|
| **API** | FastAPI + Pydantic + LLM (Groq) | Sumarização da partida, perfil de jogador e narração personalizada |
| **Interface** | Streamlit + LangChain (agente ReAct + tools) | Exploração interativa, gráficos, comparação de jogadores e um assistente que responde perguntas |

## Funcionalidades

- **Perfil de jogador**: minutos jogados, passes (certos/total), finalizações, desarmes, gols, assistências, xG, faltas e cartões.
- **Sumarização de eventos**: gols, assistências, cartões e substituições viram um texto descritivo gerado por LLM.
- **Narração personalizada**: estilos *formal*, *humorístico* e *técnico*.
- **Agente ReAct**: responde perguntas como *"Quem deu mais passes na partida?"* ou *"Qual jogador teve mais finalizações no primeiro tempo?"*.

## Estrutura do projeto

```
app/
  core/              # lógica compartilhada (sem Streamlit/FastAPI)
    data.py          #   acesso ao StatsBomb (get_raw_match_data)
    stats.py         #   placar, eventos principais, perfil, ranking, comparação
    llm.py prompts.py summary.py   # LLM (Groq): resumo e narração
    agent_tools.py   #   funções usadas como ferramentas do agente
  api/               # versão FastAPI  (main.py, schemas.py)
  streamlit_app/     # versão Streamlit (main.py, charts.py, agent.py)
docs/                # passo a passo de instalação, testes e entrega
tests/               # testes automatizados (dados sintéticos, sem internet)
requirements.txt  .env.example
```

## Configuração do ambiente

Requer **Python 3.10+** (testado com 3.13).

```bash
python -m venv venv
# Windows (PowerShell):  .\venv\Scripts\Activate.ps1
# Linux/macOS:           source venv/bin/activate
pip install -r requirements.txt
```

Crie o arquivo `.env` a partir do exemplo e preencha a chave gratuita do Groq
(<https://console.groq.com/keys>):

```bash
cp .env.example .env      # Windows: copy .env.example .env
```

> Sem `GROQ_API_KEY` tudo funciona **exceto** resumo, narração e assistente (a API responde `503` e o Streamlit avisa).

## Como executar

**API (FastAPI)** — na raiz do projeto:
```bash
uvicorn app.api.main:app --reload
```
Documentação interativa em <http://127.0.0.1:8000/docs>.

**Interface (Streamlit)** — na raiz do projeto:
```bash
streamlit run app/streamlit_app/main.py
```

**Testes:**
```bash
python -m pytest -q
```

## Exemplos de entrada e saída

> Os valores abaixo são **ilustrativos** (o texto do LLM varia a cada chamada). O ID `3869685` é a final da Copa do Mundo 2022 nos dados abertos.

### `POST /match_summary`
Entrada:
```json
{ "match_id": 3869685 }
```
Saída (resumida):
```json
{
  "match_id": 3869685,
  "score": {"home_team": "Argentina", "away_team": "France", "home_score": 3, "away_score": 3, "shootout": {"Argentina": 4, "France": 2}},
  "key_events": [
    {"minute": 23, "period": 1, "kind": "gol", "team": "Argentina", "player": "Lionel Messi", "assist": null, "detail": "pênalti"}
  ],
  "summary": "Argentina e França empataram por 3 a 3 ... e a Argentina venceu nos pênaltis."
}
```

### `POST /player_profile`
Entrada:
```json
{ "match_id": 3869685, "player_name": "Messi" }
```
Saída:
```json
{
  "match_id": 3869685, "jogador": "Lionel Andrés Messi Cuccittini", "equipe": "Argentina",
  "minutos": 120, "passes": 40, "passes_certos": 34, "precisao_passe": 85.0,
  "finalizacoes": 4, "finalizacoes_no_alvo": 3, "gols": 2, "assistencias": 0, "xg": 1.6,
  "desarmes": 1, "interceptacoes": 0, "faltas": 1, "amarelos": 0, "vermelhos": 0
}
```
*(números fictícios, só para mostrar o formato; os reais saem dos dados da partida)*

### `POST /match_narration`
Entrada:
```json
{ "match_id": 3869685, "style": "humoristico" }
```
Saída:
```json
{ "match_id": 3869685, "style": "humoristico", "narration": "Senhoras e senhores, segura o coração ..." }
```
`style` aceita `formal`, `humoristico` ou `tecnico`. Entradas inválidas retornam `422`; partida inexistente `404`; jogador não encontrado `404` com sugestões de nomes.

### Agente (aba "Assistente IA" do Streamlit)
```
Pergunta: Qual jogador teve mais finalizações no primeiro tempo?
Ferramentas: ranking_jogadores({'metrica': 'finalizacoes', 'periodo': '1T', 'top': 1})
Resposta: <jogador> teve mais finalizações no 1º tempo, com N chutes.
```

## Fonte dos dados

[StatsBomb Open Data](https://github.com/statsbomb/open-data) — uso sujeito à licença e à atribuição exigidas pela StatsBomb.
