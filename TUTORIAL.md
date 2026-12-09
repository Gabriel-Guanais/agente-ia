# Tutorial — AstroGuia: Vale a pena olhar o céu hoje?

**Projeto Final — Desenvolvimento de aplicação baseada em agente inteligente (TADS)**  
**Integrantes:** Jonathan, Fillype Oliveira, Gabriel Guanais e Fernando Washinton

Este tutorial explica, passo a passo, como reproduzir o AstroGuia: configuração do ambiente, desenvolvimento, execução local e publicação na Web.

---

## 1. A ideia

Quem já foi à Chapada dos Guimarães para ver estrelas e deu de cara com o céu nublado ou com a Lua cheia apagando tudo conhece o problema: para saber se a noite vale a pena, é preciso olhar a previsão do tempo, a fase da Lua e onde estão os planetas. O AstroGuia junta essas três consultas numa conversa:

> **Usuário:** Vale a pena olhar o céu hoje na Chapada dos Guimarães?  
> **AstroGuia:** 🌟 Nota 9/10! Céu limpo e Lua nova... Saturno a noroeste, 58° acima do horizonte. Melhor horário: 22h.

### Como o agente funciona

```
Usuário ─► Streamlit (app.py)
              │
              ▼
       Agente LangChain (agent/agent.py)
       LLM + instruções (agent/prompts.py)
              │ decide quais ferramentas chamar
              ▼
       1. localizar_cidade   ─► API Open-Meteo Geocoding
       2. previsao_noite     ─► API Open-Meteo Forecast
       3. fase_da_lua        ─► cálculo local (ephem)
       4. planetas_visiveis  ─► cálculo local (ephem)
```

Na pergunta acima, o agente:

1. chama `localizar_cidade("Chapada dos Guimarães")` e obtém latitude, longitude e fuso;
2. com esses dados, chama `previsao_noite`, `fase_da_lua` e `planetas_visiveis`;
3. junta tudo em um veredito com nota, o que ver e o melhor horário.

## 2. Pré-requisitos

| Item | Onde obter |
|---|---|
| Python 3.11+ (usamos 3.12) | https://www.python.org/downloads/ |
| Git e conta no GitHub | https://git-scm.com/ · https://github.com/ |
| Chave da Groq (gratuita) | https://console.groq.com/keys |
| Conta no Render (gratuita) | https://render.com/ |

As APIs do Open-Meteo são gratuitas e **não exigem cadastro**.

## 3. Configuração do ambiente

```bash
git clone https://github.com/SEU-USUARIO/astroguia.git
cd astroguia

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

Bibliotecas principais:

- `langchain` / `langgraph`: criação do agente;
- `langchain-groq`: conexão com o LLM (OpenAI e Gemini são opcionais);
- `ephem`: cálculos astronômicos precisos e offline;
- `streamlit`: interface;
- `requests`: chamadas às APIs;
- `python-dotenv`: leitura do `.env`.

**Chave de API:** crie uma em https://console.groq.com/keys e depois:

```bash
cp .env.example .env               # Windows: copy .env.example .env
```

```
GROQ_API_KEY=gsk_sua_chave_aqui
```

> ⚠️ O `.env` está no `.gitignore` e **nunca** deve ir para o GitHub.

## 4. Desenvolvimento passo a passo

### 4.1 Ferramentas (`agent/tools.py`)

Cada ferramenta é uma função com o decorador `@tool`. O LLM recebe a **docstring** e os **tipos dos parâmetros**, e é assim que ele sabe quando e como usar cada uma.

```python
@tool
@_seguro
def fase_da_lua(data: str | None = None) -> str:
    """Informa a fase da Lua, sua iluminação e o impacto na observação do céu.

    Args:
        data: data no formato AAAA-MM-DD (padrão: hoje).
    """
    dia = _data(data, ZoneInfo("America/Sao_Paulo"))
    r = calcular_lua(dia)
    return f"Lua em {dia:%d/%m/%Y}: {r['fase']}, {r['iluminacao']:.0f}% iluminada. ..."
```

| Ferramenta | Como funciona |
|---|---|
| `localizar_cidade` | Consulta `geocoding-api.open-meteo.com` e retorna até 3 locais com coordenadas, fuso e altitude. |
| `previsao_noite` | Busca `cloud_cover` e `precipitation_probability` por hora em `api.open-meteo.com`, filtra das 19h às 4h, calcula a média de nuvens e a chuva máxima e classifica a noite: **BOM** (< 40% de nuvens), **REGULAR** ou **RUIM** (≥ 75% de nuvens ou ≥ 60% de chance de chuva). |
| `fase_da_lua` | Usa `ephem.Moon(...).phase` (% iluminado) e compara as datas de `next_full_moon` e `next_new_moon` para saber se a Lua está crescente ou minguante. |
| `planetas_visiveis` | Cria um `ephem.Observer` com as coordenadas e o horário. Para Mercúrio, Vênus, Marte, Júpiter e Saturno, calcula altitude, azimute (convertido em direção: Norte, Nordeste...) e magnitude. Considera visível acima de 10° do horizonte e avisa se o Sol ainda não se pôs. |

**Decisões de projeto:**

- **Nada de "chute" do LLM:** posições, fases e previsões vêm de cálculo ou de API. O prompt proíbe o modelo de inventá-las.
- **Erros que não quebram:** o decorador `_seguro` transforma exceções (cidade inexistente, data inválida, API fora do ar, timeout de 10 s) em mensagens `ERRO: ...`, que o agente explica ao usuário.
- **Validação:** coordenadas fora do intervalo, fuso desconhecido, hora inválida e datas fora dos 14 dias da previsão geram erro explicativo.

### 4.2 Instruções do agente (`agent/prompts.py`)

O *system prompt* define:

- **papel:** guia de observação do céu, simpático;
- **ordem de uso:** primeiro `localizar_cidade` e depois as outras três para uma avaliação completa;
- **conversão de datas:** "amanhã" e "sábado" viram AAAA-MM-DD, a partir da data de hoje, que é injetada no prompt;
- **formato da resposta:** nota de 0 a 10 com emoji, "o que ver" e "melhor horário" com uma dica prática;
- **limites:** só fala de astronomia e não repete chamadas que deram erro.

### 4.3 Criação do agente (`agent/agent.py`)

```python
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

modelo = init_chat_model("groq:llama-3.3-70b-versatile", temperature=0.1)
agente = create_agent(
    model=modelo,
    tools=[localizar_cidade, previsao_noite, fase_da_lua, planetas_visiveis],
    system_prompt=SYSTEM_PROMPT.format(data_hoje=data_hoje()),
)
```

A função `conversar()` envia o histórico (as últimas 20 mensagens, que funcionam como memória da conversa), limita o número de passos para evitar laços e devolve a resposta **mais a lista de ferramentas chamadas**, com argumentos e resultados.

### 4.4 Interface (`app.py`)

Streamlit com tema escuro "céu noturno":

- chat com `st.chat_message` e `st.chat_input`;
- perguntas de exemplo clicáveis na barra lateral;
- expansor **"Como cheguei nessa resposta"**, que mostra cada ferramenta usada (ótimo para a demonstração);
- mensagens amigáveis se faltar a chave ou se o LLM falhar.

### 4.5 Testes

```bash
pip install -r requirements-dev.txt
pytest
```

São 26 testes, sem internet e sem chave:

- **fases da Lua conferidas com eventos reais:** Lua cheia no eclipse de 17/09/2024 e Lua nova no eclipse solar de 02/10/2024;
- **pôr e nascer do Sol plausíveis** para Cuiabá;
- **classificação** bom, regular e ruim;
- **entradas inválidas** retornam `ERRO` sem exceção;
- **APIs simuladas**, incluindo timeout e cidade inexistente;
- **fluxo completo do agente** com um LLM falso que encadeia três ferramentas.

## 5. Execução local

```bash
streamlit run app.py
```

Acesse http://localhost:8501 e teste:

- "Vale a pena olhar o céu hoje na Chapada dos Guimarães?"
- "Quais planetas consigo ver hoje às 20h em Cuiabá?"
- "Qual a melhor noite dos próximos dias para ver a Via Láctea em Nobres?"
- Teste de erro: "E em Xyzlândia?" (o agente diz que não encontrou a cidade).

## 6. GitHub

Crie um repositório vazio em https://github.com/new e rode:

```bash
git init
git add .
git status            # confira: o .env NÃO pode aparecer
git commit -m "AstroGuia: agente de observação do céu"
git branch -M main
git remote add origin https://github.com/SEU-USUARIO/astroguia.git
git push -u origin main
```

## 7. Deploy no Render

O projeto inclui um `render.yaml`:

```yaml
services:
  - type: web
    name: astroguia
    runtime: python
    plan: free
    buildCommand: pip install -r requirements.txt
    startCommand: streamlit run app.py --server.port $PORT --server.address 0.0.0.0
    envVars:
      - key: PYTHON_VERSION
        value: 3.12.8
      - key: GROQ_API_KEY
        sync: false
```

**Opção A — Blueprint:** no https://dashboard.render.com, vá em **New → Blueprint**, escolha o repositório, cole a `GROQ_API_KEY` quando o Render pedir e clique em **Apply**.

**Opção B — manual:** vá em **New → Web Service** e escolha o repositório. Preencha:

- **Runtime:** Python 3
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`
- **Instance Type:** Free
- **Variáveis de ambiente:** `GROQ_API_KEY` e `PYTHON_VERSION=3.12.8`

O build leva de 3 a 5 minutos. Depois, copie o endereço `https://astroguia-xxxx.onrender.com` para o README.

> No plano gratuito, o serviço "dorme" após 15 minutos sem acesso, e o primeiro acesso depois disso leva cerca de 1 minuto. **Abra o link antes da apresentação.**

## 8. Trocar de modelo (opcional)

Defina `LLM_MODEL` no `.env` ou no Render:

| Provedor | `LLM_MODEL` | Chave |
|---|---|---|
| Groq (padrão) | `groq:llama-3.3-70b-versatile` | `GROQ_API_KEY` |
| OpenAI | `openai:gpt-4o-mini` | `OPENAI_API_KEY` |
| Google | `google_genai:gemini-2.5-flash` | `GOOGLE_API_KEY` |

Se um modelo da Groq for descontinuado, escolha outro com *tool use* em https://console.groq.com/docs/models.

## 9. Problemas comuns

| Sintoma | Solução |
|---|---|
| "GROQ_API_KEY não está definida" | Crie o `.env` ou adicione a variável no Render e faça *redeploy*. |
| `401 invalid_api_key` | Gere uma nova chave. |
| `429 rate limit` | Aguarde um minuto (limite do plano gratuito). |
| `model_decommissioned` | Troque o `LLM_MODEL` (seção 8). |
| "não foi possível acessar o serviço externo" | Instabilidade do Open-Meteo. A Lua e os planetas continuam funcionando, porque são calculados localmente. |
| Render: "No open ports detected" | Use exatamente o start command da seção 7. |

## 10. Decisões e dificuldades (roteiro para a apresentação)

- **Ideia:** resolver uma dúvida real e regional (Chapada dos Guimarães, Nobres) com um agente que combina três fontes diferentes.
- **Confiabilidade:** LLMs erram posições de planetas e fases da Lua. Por isso esses dados vêm da biblioteca `ephem`, e o clima vem de uma API.
- **Encadeamento:** o agente precisa primeiro das coordenadas para usar as demais ferramentas. Isso foi resolvido com docstrings claras e instruções explícitas no prompt.
- **Fusos e datas:** converter "amanhã" e horários locais para UTC nos cálculos astronômicos foi a parte mais delicada.
- **Noite que atravessa a meia-noite:** a previsão junta as horas de dois dias (19h às 4h).
- **Testes sem custo:** um LLM falso e APIs simuladas permitem testar tudo sem gastar chamadas.
- **Render gratuito:** o serviço "dorme"; é preciso acordá-lo antes da demonstração.
