"""Interface Streamlit do AstroGuia.

Execução local:  streamlit run app.py
"""

import base64
import json
from pathlib import Path

import streamlit as st

from agent import ConfiguracaoError, conversar, criar_agente, nome_modelo

ASSETS = Path(__file__).parent / "assets"
LOGO_PATH = ASSETS / "logo-galaxia.png"
KIT_PATH = ASSETS / "kit-astronomico.png"

st.set_page_config(
    page_title="AstroGuia — Observação do céu",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "✦",
    layout="centered",
)

ATALHOS = {
    "Chapada dos Guimarães": "Vale a pena olhar o céu hoje na Chapada dos Guimarães?",
    "Planetas em Cuiabá": "Quais planetas consigo ver hoje às 20h em Cuiabá?",
    "Via Láctea em Nobres": "Qual a melhor noite dos próximos dias para ver a Via Láctea em Nobres?",
    "Fase da Lua": "Em que fase está a Lua hoje?",
}

ROTULOS_TOOLS = {
    "localizar_cidade": "Localizar cidade",
    "previsao_noite": "Previsão da noite",
    "fase_da_lua": "Fase da Lua",
    "planetas_visiveis": "Planetas visíveis",
}


@st.cache_data(show_spinner=False)
def _img_b64(caminho: Path) -> str:
    return base64.b64encode(caminho.read_bytes()).decode("ascii")


def _injetar_estilo() -> None:
    st.markdown(
        """<style>
        @import url('https://fonts.googleapis.com/css2?family=Fredoka:wght@600;700&family=Inter:wght@400;500;600&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            -webkit-font-smoothing: antialiased;
        }

        /* Fundo clean escuro com padrão sutil de bolinhas e leve brilho central */
        .stApp {
            background-color: #131313;
            background-image:
                radial-gradient(ellipse 55% 42% at 50% 74%, rgba(235, 178, 72, 0.06), transparent 72%),
                radial-gradient(rgba(255, 255, 255, 0.048) 1px, transparent 1px);
            background-size: 100% 100%, 20px 20px;
        }

        header[data-testid="stHeader"] { background: transparent; }
        #MainMenu, footer, .stAppDeployButton { display: none; visibility: hidden; }

        .block-container {
            max-width: 680px;
            padding-top: 1.2rem;
            padding-bottom: 2.5rem;
        }

        /* Top bar discreta */
        .topbar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding-bottom: 1.1rem;
            margin-bottom: 0.6rem;
        }
        .topbar-title {
            font-size: 0.88rem;
            font-weight: 500;
            color: #C8C8C8;
            letter-spacing: -0.01em;
        }
        .topbar-pill {
            font-size: 0.75rem;
            color: #8A8A8A;
            background: #1B1B1B;
            border: 1px solid #262626;
            border-radius: 6px;
            padding: 0.28rem 0.65rem;
        }

        /* Sidebar minimalista */
        section[data-testid="stSidebar"] {
            background-color: #0D0D0D;
            border-right: 1px solid #1E1E1E;
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.25rem;
        }
        .sidebar-brand {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 0.2rem 0.35rem 1.1rem 0.35rem;
        }
        .sidebar-brand img {
            width: 28px;
            height: 28px;
            object-fit: contain;
        }
        .sidebar-brand span {
            font-weight: 600;
            font-size: 0.96rem;
            color: #ECECEC;
            letter-spacing: -0.01em;
        }
        .sidebar-label {
            font-size: 0.7rem;
            font-weight: 500;
            color: #5C5C5C;
            padding: 0.9rem 0.5rem 0.35rem 0.5rem;
        }

        section[data-testid="stSidebar"] div[data-testid="stButton"] > button {
            background: transparent;
            border: 1px solid transparent;
            color: #A8A8A8;
            justify-content: flex-start;
            text-align: left;
            padding: 0.42rem 0.6rem;
            border-radius: 6px;
            font-size: 0.84rem;
            font-weight: 400;
            transition: background 0.12s ease, color 0.12s ease;
        }
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button:hover {
            background: #191919;
            color: #F0F0F0;
        }
        section[data-testid="stSidebar"] hr {
            border-color: #1D1D1D;
            margin: 1rem 0;
        }

        /* Título hero estilo display limpo */
        .hero-title {
            font-family: 'Fredoka', 'Inter', sans-serif;
            font-size: clamp(1.85rem, 3.8vw, 2.35rem);
            font-weight: 700;
            text-align: center;
            color: #F0F0F0;
            letter-spacing: 0.02em;
            line-height: 1.08;
            margin: 0.3rem 0 0.45rem 0;
        }
        .hero-sub {
            text-align: center;
            color: #7D7D7D;
            font-size: 0.86rem;
            line-height: 1.45;
            max-width: 380px;
            margin: 0 auto 1.5rem auto;
        }

        /* Campos do formulário */
        div[data-testid="stTextInput"] input,
        div[data-testid="stSelectbox"] > div > div {
            background-color: #1E1E1E !important;
            border: 1px solid #2A2A2A !important;
            border-radius: 6px !important;
            color: #EBEBEB !important;
            font-size: 0.86rem !important;
            min-height: 38px !important;
        }
        div[data-testid="stTextInput"] input::placeholder {
            color: #666666 !important;
        }
        div[data-testid="stTextInput"] input:focus,
        div[data-testid="stSelectbox"] > div > div:focus-within {
            border-color: #555555 !important;
            box-shadow: none !important;
        }
        div[data-testid="stTextInput"] label,
        div[data-testid="stSelectbox"] label,
        div[data-testid="stRadio"] label {
            color: #A0A0A0 !important;
            font-size: 0.76rem !important;
            font-weight: 500 !important;
        }

        /* Radio horizontal em estilo segmented control limpo */
        div[data-testid="stRadio"] div[role="radiogroup"] {
            display: flex;
            gap: 0.5rem;
            width: 100%;
        }
        div[data-testid="stRadio"] div[role="radiogroup"] > label {
            flex: 1;
            background: #1B1B1B;
            border: 1px solid #2A2A2A;
            border-radius: 6px;
            padding: 0.46rem 0.75rem;
            justify-content: center;
            cursor: pointer;
            font-size: 0.83rem !important;
            color: #A8A8A8 !important;
            transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
        }
        div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {
            background: #222222;
            border-color: #8A8A8A;
            color: #F2F2F2 !important;
        }

        /* Botão principal: discreto quando vazio (secondary), destaque quando pronto (primary) */
        section.main button[kind="secondary"] {
            background-color: #212121;
            border: 1px solid #2C2C2C;
            color: #7D7D7D;
            border-radius: 6px;
            padding: 0.58rem 1rem;
            font-weight: 500;
            font-size: 0.85rem;
            margin-top: 0.25rem;
        }
        section.main button[kind="secondary"]:hover {
            background-color: #262626;
            border-color: #3A3A3A;
            color: #CCCCCC;
        }
        section.main button[kind="primary"] {
            background-color: #E87A38;
            border: 1px solid #E87A38;
            color: #111111;
            border-radius: 6px;
            padding: 0.58rem 1rem;
            font-weight: 600;
            font-size: 0.85rem;
            margin-top: 0.25rem;
        }
        section.main button[kind="primary"]:hover {
            background-color: #F28848;
            border-color: #F28848;
            color: #111111;
        }

        /* Ilustração central limpa */
        .hero-art {
            display: flex;
            justify-content: center;
            margin-top: 1.4rem;
            position: relative;
        }
        .hero-art::before {
            content: "";
            position: absolute;
            width: 340px;
            height: 170px;
            top: 24%;
            background: radial-gradient(circle, rgba(235, 178, 72, 0.11) 0%, transparent 70%);
            filter: blur(26px);
            pointer-events: none;
        }
        .hero-art img {
            width: min(410px, 90%);
            height: auto;
            position: relative;
            filter: drop-shadow(0 16px 28px rgba(0, 0, 0, 0.5));
        }

        /* Chat editorial minimalista */
        div[data-testid="stChatMessage"] {
            background-color: #181818;
            border: 1px solid #242424;
            border-radius: 8px;
            padding: 0.9rem 1.05rem;
            margin-bottom: 0.65rem;
        }
        div[data-testid="stExpander"] {
            background-color: #151515;
            border: 1px solid #242424;
            border-radius: 6px;
        }
        div[data-testid="stChatInput"] {
            background-color: #191919;
            border-radius: 8px;
        }
        </style>""",
        unsafe_allow_html=True,
    )


@st.cache_resource(show_spinner=False)
def obter_agente():
    return criar_agente()


def mostrar_ferramentas(ferramentas: list[dict]) -> None:
    if not ferramentas:
        return
    with st.expander(f"Fontes e cálculos ({len(ferramentas)})"):
        for f in ferramentas:
            st.markdown(f"**{ROTULOS_TOOLS.get(f['nome'], f['nome'])}**")
            st.code(json.dumps(f["argumentos"], ensure_ascii=False), language="json")
            if f.get("resultado"):
                st.text(f["resultado"])


_injetar_estilo()

with st.sidebar:
    if LOGO_PATH.exists():
        st.markdown(
            f'<div class="sidebar-brand"><img src="data:image/png;base64,{_img_b64(LOGO_PATH)}" alt="AstroGuia"><span>AstroGuia</span></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown('<div class="sidebar-brand"><span>AstroGuia</span></div>', unsafe_allow_html=True)

    st.markdown('<div class="sidebar-label">Atalhos</div>', unsafe_allow_html=True)
    for rotulo, prompt_atalho in ATALHOS.items():
        if st.button(rotulo, key=f"at_{rotulo}", use_container_width=True):
            st.session_state.pergunta_pendente = prompt_atalho

    st.markdown('<div class="sidebar-label">Sessão</div>', unsafe_allow_html=True)
    if st.button("Nova consulta", use_container_width=True):
        st.session_state.mensagens = []
        st.rerun()

    st.divider()
    st.caption(f"{nome_modelo()} · Open-Meteo · ephem")

if "mensagens" not in st.session_state:
    st.session_state.mensagens = []

try:
    agente = obter_agente()
except ConfiguracaoError as e:
    st.error(f"Configuração incompleta: {e}")
    st.stop()
except Exception as e:  # noqa: BLE001
    st.error(f"Não foi possível iniciar o agente: {e}")
    st.stop()

avatar_assistente = str(LOGO_PATH) if LOGO_PATH.exists() else "✦"
em_conversa = bool(st.session_state.mensagens) or ("pergunta_pendente" in st.session_state)

st.markdown(
    '<div class="topbar">'
    '<span class="topbar-title">Previsão de observação</span>'
    '<span class="topbar-pill">Open-Meteo · ephem</span>'
    "</div>",
    unsafe_allow_html=True,
)

if not em_conversa:
    st.markdown('<h1 class="hero-title">VALE A PENA OLHAR O CÉU?</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="hero-sub">Confira cobertura de nuvens, fase da Lua e planetas visíveis antes de sair.</p>',
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        cidade = st.text_input("Qual cidade?", placeholder="Ex.: Chapada dos Guimarães", key="form_cidade")
    with col2:
        quando = st.selectbox(
            "Quando?",
            ["Hoje", "Amanhã", "Neste sábado", "Nos próximos dias"],
            key="form_quando",
        )

    horario = st.radio(
        "Horário",
        ["Início da noite (20h)", "Meio da noite (22h)", "Madrugada (02h)"],
        horizontal=True,
        key="form_horario",
    )

    pronto = bool(cidade.strip())
    rotulo_cta = "Consultar previsão do céu" if pronto else "Preencha o nome da cidade para consultar"

    if st.button(rotulo_cta, type="primary" if pronto else "secondary", use_container_width=True, key="btn_consultar"):
        if pronto:
            hora_txt = horario.split("(")[1].rstrip(")")
            st.session_state.pergunta_pendente = (
                f"Vale a pena olhar o céu {quando.lower()} às {hora_txt} em {cidade.strip()}?"
            )
            st.rerun()
        else:
            st.caption("Informe uma cidade acima para iniciar a consulta.")

    if KIT_PATH.exists():
        st.markdown(
            f'<div class="hero-art"><img src="data:image/png;base64,{_img_b64(KIT_PATH)}" alt="Kit Astronômico"></div>',
            unsafe_allow_html=True,
        )
else:
    for m in st.session_state.mensagens:
        with st.chat_message(m["role"], avatar="👤" if m["role"] == "user" else avatar_assistente):
            st.markdown(m["content"])
            mostrar_ferramentas(m.get("ferramentas", []))

    pergunta = st.chat_input("Pergunte sobre outra cidade, horário ou planeta...")
    if not pergunta:
        pergunta = st.session_state.pop("pergunta_pendente", None)

    if pergunta:
        with st.chat_message("user", avatar="👤"):
            st.markdown(pergunta)

        with st.chat_message("assistant", avatar=avatar_assistente):
            with st.spinner("Consultando clima e posição dos astros..."):
                try:
                    historico = [{"role": m["role"], "content": m["content"]} for m in st.session_state.mensagens]
                    resposta = conversar(agente, historico, pergunta)
                    texto, ferramentas = resposta.texto, resposta.ferramentas_usadas
                except Exception as e:  # noqa: BLE001
                    texto = (
                        "Não foi possível consultar o modelo de linguagem no momento. Tente novamente em instantes.\n\n"
                        f"Detalhe técnico: `{type(e).__name__}: {e}`"
                    )
                    ferramentas = []
            st.markdown(texto)
            mostrar_ferramentas(ferramentas)

        st.session_state.mensagens.append({"role": "user", "content": pergunta})
        st.session_state.mensagens.append({"role": "assistant", "content": texto, "ferramentas": ferramentas})
