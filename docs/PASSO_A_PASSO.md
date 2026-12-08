# Passo a passo: configurar, testar e entregar

Guia para rodar o projeto na sua máquina, validar tudo e publicar no GitHub.
Comandos em **PowerShell (Windows)**, com o equivalente Linux/macOS quando muda.

---

## 1. Preparar a pasta

1. Extraia o `.zip` em uma pasta **nova** (não por cima da sua pasta antiga, para não misturar com o `venv` antigo).
2. Abra o terminal dentro da pasta extraída (a que contém `README.md`, `requirements.txt` e `app/`):
   ```powershell
   cd caminho\para\soccer_dashboars
   ```
3. Confirme que o Git já veio com os commits locais:
   ```powershell
   git log --oneline
   ```
   Você deve ver 7 commits novos acima do seu antigo `Fx: Title fix`.

## 2. Criar o ambiente e instalar

```powershell
python --version                      # precisa ser 3.10 ou superior
python -m venv venv
.\venv\Scripts\Activate.ps1           # Linux/macOS: source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```
> Se o PowerShell bloquear o `Activate.ps1`, rode uma vez: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Conferência rápida (não deve dar erro):
```powershell
python -c "import statsbombpy, streamlit, fastapi, langchain, langgraph, langchain_groq, groq; print('ok')"
```

## 3. Configurar a chave do Groq (ação sua, manual)

1. Crie uma conta gratuita em <https://console.groq.com> e gere uma chave em **API Keys**.
2. Copie o exemplo e edite:
   ```powershell
   copy .env.example .env
   notepad .env
   ```
3. Troque `cole_sua_chave_aqui` pela sua chave e salve. **Nunca** faça commit do `.env` (já está no `.gitignore`).

## 4. Testes automatizados (sem internet, sem chave)

```powershell
python -m pytest -q
```
Esperado: todos os testes passando (`test_stats`, `test_summary`, `test_agent_tools`, `test_api`).
Se `test_api` aparecer como *skipped*, o FastAPI/httpx não foi instalado: repita o passo 2.

## 5. Testar a API (FastAPI)

```powershell
uvicorn app.api.main:app --reload
```
Abra <http://127.0.0.1:8000/docs> e teste, nesta ordem:

| # | Chamada | Esperado |
|---|---|---|
| 1 | `GET /health` | `status: ok` e `llm_configurado: true` |
| 2 | `POST /match_summary` com `{"match_id": 3869685}` | placar, `key_events` e um `summary` em português |
| 3 | `GET /match_players/3869685` | lista de nomes dos jogadores |
| 4 | `POST /player_profile` com `{"match_id": 3869685, "player_name": "Messi"}` | JSON com minutos, passes, finalizações, desarmes etc. |
| 5 | `POST /match_narration` com `style` = `formal`, `humoristico` e `tecnico` | três textos com tons diferentes |
| 6 | Erros: `{"match_id": "abc"}` → `422`; `{"match_id": 999999999}` → `404`; `player_name: "zzzz"` → `404` com `sugestoes` | validação funcionando |

Tire **prints** dessas telas para anexar na entrega, se o professor pedir evidências.

## 6. Testar o Streamlit

Em outro terminal (com o venv ativo), na raiz do projeto:
```powershell
streamlit run app/streamlit_app/main.py
```
Checklist manual:

- [ ] **Sidebar**: escolher por competição e por ID (`3869685`); a partida carrega e mostra o placar.
- [ ] **Visão Geral**: métricas, top 5 e tabela de eventos principais.
- [ ] **Resumo e Narração**: gerar resumo; gerar os 3 estilos de narração.
- [ ] **Eventos**: filtros rápidos (gols, cartões, substituições), filtro por equipe, modo Personalizado e botão de CSV.
- [ ] **Mapa de Passes / Mapa de Chutes**: desenham sem erro.
- [ ] **Análises**: trocar período (1º/2º tempo), equipe e métrica; gráfico e tabela mudam.
- [ ] **Perfil do Jogador**: métricas, JSON e mapa de passes do jogador.
- [ ] **Comparar Jogadores**: tabela + gráfico de barras.
- [ ] **Assistente IA**: veja o passo 7.

## 7. Testar o agente ReAct

Na aba **Assistente IA** (partida `3869685` ou outra), pergunte:

1. `Quem deu mais passes na partida?`
2. `Qual jogador teve mais finalizações no primeiro tempo?`
3. `Compare Messi e Mbappé` (ou dois nomes da partida escolhida)
4. `Quais foram os gols da partida?`
5. `Mostre o perfil do jogador Zzzz` → deve dizer que não achou e sugerir nomes.

Abra o expansor **"Ferramentas usadas pelo agente"** para confirmar que a resposta veio de uma tool (e não "de cabeça"). Confira ao menos uma resposta contra a tabela da aba **Análises**.

## 8. Git: revisar e publicar

Os commits já foram criados **localmente** dentro do `.git` do zip. Nada foi enviado ao GitHub.

### 8.1 Revisar o que foi feito
```powershell
git status                 # deve estar "nothing to commit, working tree clean"
git log --oneline          # lista dos commits
git show --stat HEAD~3     # arquivos de um commit específico (troque o número)
git remote -v              # deve apontar para https://github.com/pm-ramoss/soccer_dashboars.git
git branch                 # branch atual (main)
```
Confirme que o `.env` **não** aparece: `git ls-files | findstr .env` deve mostrar só `.env.example`.

### 8.2 (Opcional) Ajustar mensagens ou remover a linha "Co-Authored-By"
Os commits trazem as linhas `Co-Authored-By` e `Claude-Session` no rodapé. Se não quiser, reescreva antes do primeiro push:
```powershell
git rebase -i a55e6b4      # a55e6b4 = seu commit antigo "Fx: Title fix"
```
No editor, troque `pick` por `reword` nos commits que quer editar, salve e edite as mensagens.
Só faça isso **antes** de enviar ao GitHub.

### 8.3 Enviar ao GitHub
```powershell
git fetch origin
git status                 # confira se há "behind" (commits novos no remoto)
git push origin main
```
- Se o `push` for recusado (*rejected*, remoto tem commits que você não tem): `git pull --rebase origin main` e depois `git push origin main`.
- Na primeira vez, o Git pode pedir login: use seu usuário `pm-ramoss` e um **Personal Access Token** como senha (GitHub → Settings → Developer settings → Tokens), ou entre pelo navegador/GitHub Desktop.

### 8.4 Se você ainda fizer ajustes depois
```powershell
git add arquivo_alterado.py
git commit -m "fix: descreve o que mudou"
git push origin main
```
Use mensagens curtas e claras (`feat:`, `fix:`, `docs:`, `test:`) — o enunciado avalia o histórico iterativo.

## 9. Checklist final antes da entrega

- [ ] `python -m pytest -q` passa
- [ ] API: os 6 testes do passo 5 OK
- [ ] Streamlit: checklist do passo 6 OK
- [ ] Agente: as perguntas do passo 7 respondem corretamente
- [ ] `git log` mostra commits claros; `.env` não está no repositório
- [ ] `git push` feito e o GitHub mostra `README.md`, `requirements.txt`, `app/`, `docs/`, `tests/`
- [ ] README renderiza bem no GitHub (exemplos, instruções)
- [ ] Link do repositório copiado para a entrega

## 10. Problemas comuns

| Sintoma | Causa provável / solução |
|---|---|
| `ModuleNotFoundError: app` ao rodar `uvicorn`/`pytest` | Você não está na **raiz** do projeto. Entre na pasta que contém `app/`. |
| `503 GROQ_API_KEY não configurada` | `.env` ausente/sem chave, ou reinicie o `uvicorn`/`streamlit` depois de criar o `.env`. |
| `pip install` falha com conflito de `langchain`/`langgraph` | Rode `pip install -r requirements.txt` num venv novo. Se persistir, me envie o erro completo. |
| `404 model_not_found` do Groq | O modelo do `.env` não está liberado para a sua chave. O app agora escolhe sozinho um modelo disponível; para ver quais existem, abra `GET /health` (campo `modelo`) ou apague a linha `GROQ_MODEL` do `.env`. |
| Erro `429`/*rate limit* do Groq | Limite do plano gratuito: aguarde um minuto ou troque `GROQ_MODEL` no `.env` (ex.: `llama-3.1-8b-instant`). |
| Agente responde "erro ao consultar" | Veja a mensagem: normalmente chave inválida, limite ou modelo sem suporte a tools. |
| Partida demora a carregar | Primeiro acesso baixa os eventos do GitHub do StatsBomb; depois fica em cache. |
| Aviso `NoAuthWarning` do statsbombpy | Normal para os dados abertos; já é silenciado no código. |
