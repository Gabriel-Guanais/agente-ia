"""Interface Streamlit do AstroGuia.

Execução local:  streamlit run app.py
"""

import base64
from pathlib import Path

import streamlit as st

from agent import ConfiguracaoError, conversar, criar_agente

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
    "Fase da Lua hoje": "Em que fase está a Lua hoje?",
}

FOLLOW_UPS = [
    ("E amanhã?", "E amanhã nesse mesmo lugar, melhora ou piora?"),
    ("Via Láctea", "Qual o melhor horário desta semana para ver a Via Láctea aí?"),
    ("Fase da Lua", "Quando será a próxima Lua Nova para céu bem escuro?"),
]

ROTULOS_TOOLS = {
    "localizar_cidade": "Localizar cidade",
    "previsao_noite": "Previsão da noite",
    "fase_da_lua": "Fase da Lua",
    "planetas_visiveis": "Planetas visíveis",
}


@st.cache_data(show_spinner=False)
def _img_b64(caminho: Path) -> str:
    return base64.b64encode(caminho.read_bytes()).decode("ascii")


def _injetar_estilo(em_conversa: bool) -> None:
    padding_inferior = "6.5rem" if em_conversa else "2rem"
    st.markdown(
        f"""<style>
        @import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@600;700&family=DM+Sans:wght@400;500;600&display=swap');

        html, body, [class*="css"] {{
            font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            -webkit-font-smoothing: antialiased;
        }}

        /* Fundo noturno limpo com padrão sutil de bolinhas e leve brilho âmbar */
        .stApp {{
            background-color: #0C0F18;
            background-image:
                radial-gradient(ellipse 56% 42% at 50% 74%, rgba(240, 180, 76, 0.08), transparent 72%),
                radial-gradient(rgba(220, 228, 255, 0.055) 1px, transparent 1px);
            background-size: 100% 100%, 20px 20px;
        }}

        /* Oculta chrome de desenvolvimento do Streamlit mantendo toggle da sidebar */
        header[data-testid="stHeader"] {{ background: transparent; }}
        [data-testid="stAppDeployButton"],
        [data-testid="stToolbarActions"],
        .stDeployButton,
        #MainMenu,
        footer {{
            display: none !important;
            visibility: hidden !important;
        }}

        .block-container {{
            max-width: 680px;
            padding-top: 1.1rem;
            padding-bottom: {padding_inferior};
        }}

        /* Top bar discreta */
        .topbar {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding-bottom: 0.9rem;
            margin-bottom: 0.4rem;
        }}
        .topbar-title {{
            font-size: 0.88rem;
            font-weight: 500;
            color: #C7D0E2;
            letter-spacing: -0.01em;
        }}
        .topbar-pill {{
            font-size: 0.75rem;
            color: #9AA6BD;
            background: #131826;
            border: 1px solid #222B40;
            border-radius: 6px;
            padding: 0.26rem 0.65rem;
        }}

        /* Sidebar minimalista */
        section[data-testid="stSidebar"] {{
            background-color: #080A11;
            border-right: 1px solid #192033;
        }}
        section[data-testid="stSidebar"] .block-container {{
            padding-top: 1.2rem;
        }}
        .sidebar-brand {{
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 0.2rem 0.35rem 1rem 0.35rem;
        }}
        .sidebar-brand img {{
            width: 28px;
            height: 28px;
            object-fit: contain;
        }}
        .sidebar-brand span {{
            font-family: 'Bricolage Grotesque', 'DM Sans', sans-serif;
            font-weight: 700;
            font-size: 1.02rem;
            color: #EEF1F8;
            letter-spacing: -0.01em;
        }}
        .sidebar-label {{
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            color: #94A0B8;
            padding: 0.85rem 0.45rem 0.35rem 0.45rem;
        }}

        /* Alinhamento consistente à esquerda nos botões da sidebar */
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button {{
            background: transparent;
            border: 1px solid transparent;
            color: #B8C2D6;
            justify-content: flex-start !important;
            text-align: left !important;
            padding: 0.48rem 0.6rem;
            border-radius: 6px;
            font-size: 0.86rem;
            font-weight: 400;
            min-height: 40px;
            transition: background 0.12s ease, color 0.12s ease;
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button p {{
            text-align: left !important;
            width: 100%;
        }}
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button:hover {{
            background: #141927;
            color: #F4F7FC;
        }}
        section[data-testid="stSidebar"] hr {{
            border-color: #192033;
            margin: 1rem 0;
        }}
        .sidebar-credit {{
            font-size: 0.76rem;
            color: #8E9AB0;
            line-height: 1.45;
            padding: 0 0.45rem;
        }}

        /* Título hero editorial */
        .hero-title {{
            font-family: 'Bricolage Grotesque', 'DM Sans', sans-serif;
            font-size: clamp(1.9rem, 4vw, 2.45rem);
            font-weight: 700;
            text-align: center;
            color: #F3F5FA;
            letter-spacing: -0.02em;
            line-height: 1.08;
            margin: 0.25rem 0 0.45rem 0;
        }}
        .hero-sub {{
            text-align: center;
            color: #9AA6BD;
            font-size: 0.9rem;
            line-height: 1.45;
            max-width: 410px;
            margin: 0 auto 1.35rem auto;
        }}

        /* Superfície sutil agrupando o formulário */
        div[data-testid="stForm"] {{
            background: rgba(18, 23, 37, 0.72);
            border: 1px solid #20283E;
            border-radius: 10px;
            padding: 1.05rem 1.15rem 1.1rem 1.15rem;
        }}

        /* Campos do formulário com alvo >= 44px e contraste AA */
        div[data-testid="stTextInput"] input,
        div[data-testid="stSelectbox"] > div > div {{
            background-color: #141926 !important;
            border: 1px solid #28324A !important;
            border-radius: 7px !important;
            color: #EEF1F8 !important;
            font-size: 0.88rem !important;
            min-height: 44px !important;
        }}
        div[data-testid="stTextInput"] input::placeholder {{
            color: #8E9AB0 !important;
            opacity: 1 !important;
        }}
        div[data-testid="stTextInput"] input:focus,
        div[data-testid="stSelectbox"] > div > div:focus-within {{
            border-color: #F0B44C !important;
            outline: 2px solid rgba(240, 180, 76, 0.35) !important;
            outline-offset: 1px !important;
        }}
        div[data-testid="stTextInput"] label,
        div[data-testid="stSelectbox"] label,
        div[data-testid="stRadio"] label {{
            color: #B4BED2 !important;
            font-size: 0.78rem !important;
            font-weight: 500 !important;
        }}

        /* Radio horizontal responsivo com wrap */
        div[data-testid="stRadio"] div[role="radiogroup"] {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
            width: 100%;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] > label {{
            flex: 1 1 130px;
            min-height: 44px;
            background: #141926;
            border: 1px solid #28324A;
            border-radius: 7px;
            padding: 0.48rem 0.75rem;
            justify-content: center;
            cursor: pointer;
            font-size: 0.84rem !important;
            color: #B4BED2 !important;
            transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {{
            background: #1C2336;
            border-color: #F0B44C;
            color: #F4F7FC !important;
        }}

        /* Botão principal do formulário (dourado lunar unificado) */
        div[data-testid="stFormSubmitButton"] > button {{
            background-color: #F0B44C;
            border: 1px solid #F0B44C;
            color: #0C0F18;
            border-radius: 7px;
            min-height: 44px;
            font-weight: 600;
            font-size: 0.9rem;
            margin-top: 0.35rem;
            transition: background 0.15s ease, transform 0.12s ease;
        }}
        div[data-testid="stFormSubmitButton"] > button:hover {{
            background-color: #F6C367;
            border-color: #F6C367;
            color: #0C0F18;
        }}
        button:focus-visible {{
            outline: 2px solid #F0B44C !important;
            outline-offset: 2px !important;
        }}

        /* Chips de follow-up no chat */
        .followup-row div[data-testid="stButton"] > button {{
            background: #141926;
            border: 1px solid #263047;
            color: #C7D0E2;
            border-radius: 7px;
            min-height: 38px;
            font-size: 0.82rem;
            font-weight: 500;
        }}
        .followup-row div[data-testid="stButton"] > button:hover {{
            border-color: #F0B44C;
            color: #F4F7FC;
        }}

        /* Ilustração central com brilho suave */
        .hero-art {{
            display: flex;
            justify-content: center;
            margin-top: 1.15rem;
            position: relative;
        }}
        .hero-art::before {{
            content: "";
            position: absolute;
            width: 340px;
            height: 165px;
            top: 22%;
            background: radial-gradient(circle, rgba(240, 180, 76, 0.14) 0%, transparent 70%);
            filter: blur(26px);
            pointer-events: none;
        }}
        .hero-art img {{
            width: min(390px, 88%);
            height: auto;
            position: relative;
            filter: drop-shadow(0 16px 28px rgba(0, 0, 0, 0.55));
        }}

        /* Chat editorial minimalista */
        div[data-testid="stChatMessage"] {{
            background-color: rgba(18, 23, 37, 0.82);
            border: 1px solid #20283E;
            border-radius: 10px;
            padding: 0.95rem 1.1rem;
            margin-bottom: 0.7rem;
        }}
        div[data-testid="stExpander"] {{
            background-color: #111624;
            border: 1px solid #20283E;
            border-radius: 8px;
        }}
        div[data-testid="stChatInput"] {{
            background-color: #141926;
            border-radius: 10px;
        }}
        .fonte-bloco {{
            font-size: 0.82rem;
            color: #B4BED2;
            line-height: 1.5;
            padding: 0.45rem 0.65rem;
            background: #0D111C;
            border: 1px solid #20283E;
            border-radius: 6px;
            margin-bottom: 0.65rem;
            white-space: pre-wrap;
        }}
        </style>""",
        unsafe_allow_html=True,
    )


@st.cache_resource(show_spinner=False)
def obter_agente():
    return criar_agente()


def _formatar_args(args: dict) -> str:
    if not args:
        return "Sem parâmetros adicionais"
    return " · ".join(f"{k}: {v}" for k, v in args.items())


def mostrar_ferramentas(ferramentas: list[dict]) -> None:
    if not ferramentas:
        return
    with st.expander(f"Fontes e cálculos ({len(ferramentas)})"):
        for f in ferramentas:
            titulo = ROTULOS_TOOLS.get(f["nome"], f["nome"])
            st.markdown(f"**{titulo}** — `{_formatar_args(f.get('argumentos') or {})}`")
            if f.get("resultado"):
                st.markdown(f'<div class="fonte-bloco">{f["resultado"]}</div>', unsafe_allow_html=True)


if "mensagens" not in st.session_state:
    st.session_state.mensagens = []
if "confirmar_reset" not in st.session_state:
    st.session_state.confirmar_reset = False

em_conversa = bool(st.session_state.mensagens) or ("pergunta_pendente" in st.session_state)
_injetar_estilo(em_conversa)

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
            st.session_state.mensagens = []
            st.session_state.confirmar_reset = False
            st.session_state.pergunta_pendente = prompt_atalho
            st.rerun()

    st.markdown('<div class="sidebar-label">Sessão</div>', unsafe_allow_html=True)
    if st.session_state.mensagens and st.session_state.confirmar_reset:
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Confirmar", key="btn_confirma_reset", use_container_width=True):
                st.session_state.mensagens = []
                st.session_state.confirmar_reset = False
                st.rerun()
        with c2:
            if st.button("Cancelar", key="btn_cancela_reset", use_container_width=True):
                st.session_state.confirmar_reset = False
                st.rerun()
    else:
        if st.button("Nova consulta", key="btn_nova", use_container_width=True):
            if st.session_state.mensagens:
                st.session_state.confirmar_reset = True
                st.rerun()
            else:
                st.session_state.mensagens = []

    st.divider()
    st.markdown(
        '<div class="sidebar-credit">Dados climáticos: Open-Meteo<br>Efemérides: cálculo astronômico local</div>',
        unsafe_allow_html=True,
    )

try:
    agente = obter_agente()
except ConfiguracaoError:
    st.error("A chave de API do modelo não está configurada. Confira o arquivo `.env` ou as variáveis de ambiente.")
    st.stop()
except Exception:  # noqa: BLE001
    st.error("Não foi possível inicializar o AstroGuia agora. Recarregue a página em instantes.")
    st.stop()

avatar_assistente = str(LOGO_PATH) if LOGO_PATH.exists() else ":material/auto_awesome:"
avatar_usuario = ":material/person:"

st.markdown(
    '<div class="topbar">'
    '<span class="topbar-title">Previsão de observação</span>'
    '<span class="topbar-pill">Qualquer cidade · Dados ao vivo</span>'
    "</div>",
    unsafe_allow_html=True,
)

if not em_conversa:
    st.markdown('<h1 class="hero-title">VALE A PENA OLHAR O CÉU?</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="hero-sub">Confira cobertura de nuvens, fase da Lua e planetas visíveis em qualquer cidade antes de sair.</p>',
        unsafe_allow_html=True,
    )

    with st.form("consulta_ceu", border=False):
        col1, col2 = st.columns(2)
        with col1:
            cidade = st.text_input(
                "Qual cidade?",
                placeholder="Ex.: Chapada dos Guimarães, Curitiba...",
                key="form_cidade",
            )
        with col2:
            quando = st.selectbox(
                "Quando?",
                ["Hoje", "Amanhã", "Neste sábado", "Nos próximos dias"],
                key="form_quando",
            )

        horario = st.radio(
            "Horário",
            ["20h · Início", "22h · Meio da noite", "02h · Madrugada"],
            horizontal=True,
            key="form_horario",
        )

        enviado = st.form_submit_button("Consultar previsão do céu", type="primary", use_container_width=True)

    if enviado:
        if cidade.strip():
            hora_txt = horario.split("·")[0].strip()
            st.session_state.pergunta_pendente = (
                f"Vale a pena olhar o céu {quando.lower()} às {hora_txt} em {cidade.strip()}?"
            )
            st.rerun()
        else:
            st.warning("Digite o nome de uma cidade acima (ex.: Cuiabá, São Paulo ou Lisboa) para consultar.")

    if KIT_PATH.exists():
        st.markdown(
            f'<div class="hero-art"><img src="data:image/png;base64,{_img_b64(KIT_PATH)}" alt="Kit Astronômico"></div>',
            unsafe_allow_html=True,
        )
else:
    for m in st.session_state.mensagens:
        with st.chat_message(m["role"], avatar=avatar_usuario if m["role"] == "user" else avatar_assistente):
            st.markdown(m["content"])
            mostrar_ferramentas(m.get("ferramentas", []))

    pergunta = st.chat_input("Pergunte sobre outra cidade, horário ou planeta...")
    if not pergunta:
        pergunta = st.session_state.pop("pergunta_pendente", None)

    if pergunta:
        with st.chat_message("user", avatar=avatar_usuario):
            st.markdown(pergunta)

        erro_consulta = False
        with st.chat_message("assistant", avatar=avatar_assistente):
            with st.spinner("Consultando clima e posição dos astros..."):
                try:
                    historico = [{"role": m["role"], "content": m["content"]} for m in st.session_state.mensagens]
                    resposta = conversar(agente, historico, pergunta)
                    texto, ferramentas = resposta.texto, resposta.ferramentas_usadas
                except Exception:  # noqa: BLE001
                    erro_consulta = True
                    texto = ""
                    ferramentas = []

            if erro_consulta:
                st.warning("Não consegui falar com o modelo agora. Tente novamente em instantes.")
                st.session_state.ultima_pergunta_erro = pergunta
            else:
                st.session_state.pop("ultima_pergunta_erro", None)
                st.markdown(texto)
                mostrar_ferramentas(ferramentas)

        if not erro_consulta:
            st.session_state.mensagens.append({"role": "user", "content": pergunta})
            st.session_state.mensagens.append({"role": "assistant", "content": texto, "ferramentas": ferramentas})

    # Botão de tentar novamente em caso de falha transitória
    if st.session_state.get("ultima_pergunta_erro"):
        if st.button("Tentar novamente", type="primary", key="btn_retry"):
            st.session_state.pergunta_pendente = st.session_state.pop("ultima_pergunta_erro")
            st.rerun()
    elif st.session_state.mensagens:
        st.markdown('<div class="followup-row">', unsafe_allow_html=True)
        cols = st.columns(len(FOLLOW_UPS))
        for idx, (rotulo, prompt_fu) in enumerate(FOLLOW_UPS):
            with cols[idx]:
                if st.button(rotulo, key=f"fu_{idx}", use_container_width=True):
                    st.session_state.pergunta_pendente = prompt_fu
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
