# 🔭 AstroGuia — Vale a pena olhar o céu hoje?

Agente inteligente (Python + LangChain) que responde **se a noite vale a pena para observar o céu** em qualquer cidade e diz **o que ver, para onde olhar e em qual horário**. Para isso, cruza a previsão de nuvens, a fase da Lua e a posição dos planetas.

> "Vale a pena olhar o céu hoje na Chapada dos Guimarães?"  
> → 🌟 **Nota 9/10** — céu limpo e Lua nova. Saturno a noroeste, 58° acima do horizonte...

**Projeto Final — Desenvolvimento de aplicação baseada em agente inteligente (TADS)**  
**Integrantes:** Jonathan · Fillype Oliveira · Gabriel Guanais · Fernando Washinton

🔗 **Aplicação publicada:** `https://SEU-APP.onrender.com` *(substituir após o deploy)*  
📘 **Tutorial:** [TUTORIAL.md](TUTORIAL.md)

## Ferramentas do agente

| Ferramenta | O que faz | Fonte |
|---|---|---|
| `localizar_cidade` | Nome da cidade → latitude, longitude e fuso | API Open-Meteo Geocoding |
| `previsao_noite` | Nuvens e chuva das 19h às 4h e uma avaliação (bom/regular/ruim) | API Open-Meteo Forecast |
| `fase_da_lua` | Fase, % iluminada, impacto na observação e próximas luas cheia e nova | Cálculo local (`ephem`) |
| `planetas_visiveis` | Planetas acima do horizonte, direção, altura, brilho, pôr e nascer do Sol | Cálculo local (`ephem`) |

As APIs são gratuitas e não exigem chave. O LLM **não inventa** posições nem previsões: ele só decide quais ferramentas chamar e monta a resposta com o que elas retornam.

## Executar localmente

```bash
git clone https://github.com/SEU-USUARIO/astroguia.git
cd astroguia
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
# edite o .env e coloque sua GROQ_API_KEY (grátis em https://console.groq.com/keys)
streamlit run app.py
```

Testes: `pip install -r requirements-dev.txt && pytest` (26 testes, sem internet e sem chave).

## Estrutura

```
astroguia/
├── app.py            # Interface Streamlit
├── agent/
│   ├── agent.py      # Criação do agente (create_agent) e execução
│   ├── prompts.py    # Instruções de sistema
│   └── tools.py      # As 4 ferramentas
├── tests/
├── requirements.txt
├── render.yaml       # Deploy no Render
└── .env.example      # Modelo de variáveis (sem credenciais)
```

**Tecnologias:** Python 3.12 · LangChain 1.x · Groq (Llama 3.3 70B; trocável por OpenAI ou Gemini) · ephem · Streamlit · Render
