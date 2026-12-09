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
    page_title="AstroGuia — Vale a pena olhar o céu hoje?",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "🔭",
    layout="centered",
)

EXEMPLOS = [
    ("🌌", "Céu hoje na Chapada"),
    ("🪐", "Planetas às 20h em Cuiabá"),
    ("✨", "Via Láctea em Nobres"),
    ("🌙", "Fase da Lua hoje"),
]

PERGUNTAS_EXEMPLOS = {
    "Céu hoje na Chapada": "Vale a pena olhar o céu hoje na Chapada dos Guimarães?",
    "Planetas às 20h em Cuiabá": "Quais planetas consigo ver hoje às 20h em Cuiabá?",
    "Via Láctea em Nobres": "Qual a melhor noite dos próximos dias para ver a Via Láctea em Nobres?",
    "Fase da Lua hoje": "Em que fase está a Lua hoje?",
}

ROTULOS_TOOLS = {
    "localizar_cidade": "📍 Localizar cidade",
    "previsao_noite": "☁️ Previsão da noite",
    "fase_da_lua": "🌙 Fase da Lua",
    "planetas_visiveis": "🪐 Planetas visíveis",
}


@st.cache_data(show_spinner=False)
def _img_b64(caminho: Path) -> str:
    return base64.b64encode(caminho.read_bytes()).decode("ascii")


def _injetar_estilo() -> None:
    st.markdown(
        """<style>
        @import url('https://fonts.googleapis.com/css2?family=Fredoka:wght@600;700&family=Plus+Jakarta+Sans:wght@400;500;600&display=swap');

        html, body, [class*="css"] {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        /* Fundo clean escuro com bolinhas sutis e leve brilho central */
        .stApp {
            background-color: #141414;
            background-image:
                radial-gradient(ellipse 60% 45% at 50% 68%, rgba(245, 192, 74, 0.065), transparent 72%),
                radial-gradient(rgba(255, 255, 255, 0.055) 1px, transparent 1px);
            background-size: 100% 100%, 22px 22px;
        }

        /* Esconde barra superior padrão deixando apenas o botão de recolher sidebar limpo */
        header[data-testid="stHeader"] {
            background: transparent;
        }
        #MainMenu, footer { visibility: hidden; }

        /* Container principal mais compacto e centralizado */
        .block-container {
            max-width: 720px;
            padding-top: 1.4rem;
            padding-bottom: 5rem;
        }

        /* Sidebar minimalista */
        section[data-testid="stSidebar"] {
            background-color: #0E0E0E;
            border-right: 1px solid #222222;
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.4rem;
        }
        .sidebar-brand {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 0.25rem 0.2rem 1rem 0.2rem;
            margin-bottom: 0.4rem;
        }
        .sidebar-brand img {
            width: 30px;
            height: 30px;
            object-fit: contain;
        }
        .sidebar-brand span {
            font-weight: 600;
            font-size: 1.05rem;
            color: #F2F2F2;
            letter-spacing: -0.01em;
        }
        .sidebar-section {
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #6E6E6E;
            margin: 0.9rem 0 0.35rem 0.2rem;
        }

        /* Botões flat na sidebar */
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button {
            background: transparent;
            border: 1px solid transparent;
            color: #BDBDBD;
            justify-content: flex-start;
            text-align: left;
            padding: 0.48rem 0.7rem;
            border-radius: 8px;
            font-size: 0.87rem;
            font-weight: 500;
            transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
        }
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button:hover {
            background: #1C1C1C;
            border-color: #2A2A2A;
            color: #F2F2F2;
        }

        /* Título hero estilo sketch/display limpo */
        .hero-title {
            font-family: 'Fredoka', 'Plus Jakarta Sans', sans-serif;
            font-size: clamp(1.9rem, 4vw, 2.55rem);
            font-weight: 700;
            text-align: center;
            color: #F4F4F4;
            letter-spacing: 0.02em;
            line-height: 1.1;
            margin: 0.2rem 0 0.5rem 0;
        }
        .hero-sub {
            text-align: center;
            color: #8E8E8E;
            font-size: 0.92rem;
            line-height: 1.45;
            max-width: 420px;
            margin: 0 auto 1.1rem auto;
        }

        /* Inputs e botões do formulário central */
        div[data-testid="stTextInput"] input,
        div[data-testid="stSelectbox"] > div > div {
            background-color: #1E1E1E !important;
            border: 1px solid #2D2D2D !important;
            border-radius: 9px !important;
            color: #F2F2F2 !important;
            font-size: 0.9rem !important;
        }
        div[data-testid="stTextInput"] input:focus,
        div[data-testid="stSelectbox"] > div > div:focus-within {
            border-color: #F5C04A !important;
            box-shadow: 0 0 0 1px rgba(245, 192, 74, 0.25) !important;
        }
        div[data-testid="stTextInput"] label,
        div[data-testid="stSelectbox"] label,
        div[data-testid="stRadio"] label {
            color: #B0B0B0 !important;
            font-size: 0.8rem !important;
            font-weight: 500 !important;
        }

        /* Botão principal minimalista */
        .main-cta div[data-testid="stButton"] > button {
            background-color: #242424;
            border: 1px solid #333333;
            color: #E8E8E8;
            border-radius: 10px;
            padding: 0.65rem 1rem;
            font-weight: 600;
            font-size: 0.92rem;
            transition: all 0.18s ease;
        }
        .main-cta div[data-testid="stButton"] > button:hover {
            background-color: #F5C04A;
            border-color: #F5C04A;
            color: #141414;
        }

        /* Radio horizontal em estilo pill */
        div[data-testid="stRadio"] > div {
            gap: 0.5rem;
        }
        div[data-testid="stRadio"] div[role="radiogroup"] {
            display: flex;
            gap: 0.5rem;
            width: 100%;
        }
        div[data-testid="stRadio"] div[role="radiogroup"] > label {
            flex: 1;
            background: #1B1B1B;
            border: 1px solid #2C2C2C;
            border-radius: 9px;
            padding: 0.5rem 0.8rem;
            justify-content: center;
            cursor: pointer;
            transition: border-color 0.15s ease, background 0.15s ease;
        }
        div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {
            background: #232323;
            border-color: #F5C04A;
            color: #F5F5F5;
        }

        /* Ilustração central com leve brilho */
        .hero-art {
            display: flex;
            justify-content: center;
            margin-top: 0.9rem;
            position: relative;
        }
        .hero-art::before {
            content: "";
            position: absolute;
            width: 310px;
            height: 150px;
            top: 20%;
            background: radial-gradient(circle, rgba(245, 192, 74, 0.13) 0%, transparent 70%);
            filter: blur(22px);
            pointer-events: none;
        }
        .hero-art img {
            width: min(365px, 88%);
            height: auto;
            position: relative;
            filter: drop-shadow(0 18px 28px rgba(0, 0, 0, 0.55));
        }

        /* Chat messages & expander */
        div[data-testid="stChatMessage"] {
            background-color: rgba(28, 28, 28, 0.85);
            border: 1px solid #272727;
            border-radius: 12px;
            padding: 0.85rem 1rem;
            margin-bottom: 0.7rem;
        }
        div[data-testid="stExpander"] {
            background-color: #191919;
            border: 1px solid #282828;
            border-radius: 10px;
        }
        div[data-testid="stChatInput"] {
            background-color: #1A1A1A;
            border-radius: 12px;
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
    with st.expander(f"🔧 Como cheguei nessa resposta ({len(ferramentas)} ferramentas)"):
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
        st.markdown('<div class="sidebar-brand"><span>🔭 AstroGuia</span></div>', unsafe_allow_html=True)

    st.markdown('<div class="sidebar-section">Sugestões rápidas</div>', unsafe_allow_html=True)
    for icone, rotulo in EXEMPLOS:
        if st.button(f"{icone}  {rotulo}", key=f"ex_{rotulo}", use_container_width=True):
            st.session_state.pergunta_pendente = PERGUNTAS_EXEMPLOS[rotulo]

    st.markdown('<div class="sidebar-section">Conversa</div>', unsafe_allow_html=True)
    if st.button("🗑️  Nova conversa", use_container_width=True):
        st.session_state.mensagens = []
        st.rerun()

    st.divider()
    st.caption(f"Modelo: `{nome_modelo()}`")
    st.caption("Dados: Open-Meteo · ephem")

if "mensagens" not in st.session_state:
    st.session_state.mensagens = []

try:
    agente = obter_agente()
except ConfiguracaoError as e:
    st.error(f"⚙️ Configuração incompleta: {e}")
    st.stop()
except Exception as e:  # noqa: BLE001
    st.error(f"Não foi possível iniciar o agente: {e}")
    st.stop()

avatar_assistente = str(LOGO_PATH) if LOGO_PATH.exists() else "🔭"

# Estado inicial limpo (sem mensagens), inspirado no layout minimalista
if not st.session_state.mensagens and "pergunta_pendente" not in st.session_state:
    st.markdown('<h1 class="hero-title">VALE A PENA OLHAR O CÉU?</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="hero-sub">Descubra se a noite estará limpa, a fase da Lua e quais planetas observar antes de sair.</p>',
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        cidade = st.text_input("Qual cidade?", placeholder="Ex.: Chapada dos Guimarães", key="form_cidade")
    with col2:
        quando = st.selectbox(
            "Quando observar?",
            ["Hoje", "Amanhã", "Neste sábado", "Nos próximos dias"],
            key="form_quando",
        )

    horario = st.radio(
        "Horário preferido",
        ["Início da noite (20h)", "Meio da noite (22h)", "Madrugada (02h)"],
        horizontal=True,
        key="form_horario",
    )

    st.markdown('<div class="main-cta">', unsafe_allow_html=True)
    rotulo_cta = "🔭 Verificar o céu agora" if cidade.strip() else "Informe uma cidade para consultar o céu"
    if st.button(rotulo_cta, use_container_width=True, key="btn_consultar"):
        if cidade.strip():
            hora_txt = horario.split("(")[1].rstrip(")")
            st.session_state.pergunta_pendente = (
                f"Vale a pena olhar o céu {quando.lower()} às {hora_txt} em {cidade.strip()}?"
            )
            st.rerun()
        else:
            st.warning("Digite o nome de uma cidade acima para consultar.")
    st.markdown("</div>", unsafe_allow_html=True)

    if KIT_PATH.exists():
        st.markdown(
            f'<div class="hero-art"><img src="data:image/png;base64,{_img_b64(KIT_PATH)}" alt="Kit Astronômico"></div>',
            unsafe_allow_html=True,
        )
else:
    st.markdown('<h1 class="hero-title" style="font-size:1.75rem; margin-bottom:1.1rem;">ASTROGUIA</h1>', unsafe_allow_html=True)

for m in st.session_state.mensagens:
    with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else avatar_assistente):
        st.markdown(m["content"])
        mostrar_ferramentas(m.get("ferramentas", []))

pergunta = st.chat_input("Pergunte sobre o céu de qualquer cidade...")
if not pergunta:
    pergunta = st.session_state.pop("pergunta_pendente", None)

if pergunta:
    with st.chat_message("user", avatar="🧑"):
        st.markdown(pergunta)

    with st.chat_message("assistant", avatar=avatar_assistente):
        with st.spinner("Olhando para o céu..."):
            try:
                historico = [{"role": m["role"], "content": m["content"]} for m in st.session_state.mensagens]
                resposta = conversar(agente, historico, pergunta)
                texto, ferramentas = resposta.texto, resposta.ferramentas_usadas
            except Exception as e:  # noqa: BLE001 - falhas do LLM (limite, rede, chave)
                texto = (
                    "⚠️ Tive um problema ao falar com o modelo de linguagem. Tente novamente em instantes.\n\n"
                    f"Detalhe técnico: `{type(e).__name__}: {e}`"
                )
                ferramentas = []
        st.markdown(texto)
        mostrar_ferramentas(ferramentas)

    st.session_state.mensagens.append({"role": "user", "content": pergunta})
    st.session_state.mensagens.append({"role": "assistant", "content": texto, "ferramentas": ferramentas})
