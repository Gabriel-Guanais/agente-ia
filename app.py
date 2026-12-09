"""Interface Streamlit do AstroGuia.

Execução local:  streamlit run app.py
"""

import base64
import html
import re
from pathlib import Path

import streamlit as st

from agent import ConfiguracaoError, conversar, criar_agente

ASSETS = Path(__file__).parent / "assets"
LOGO_PATH = ASSETS / "logo-galaxia.png"
HERO_PATH = ASSETS / "gato-astrologo.png"
FASES_DIR = ASSETS / "fases"
CEU_DIR = ASSETS / "ceu"

IMAGENS_LUA = {
    "lua nova": FASES_DIR / "lua-nova.jpg",
    "crescente côncava": FASES_DIR / "lua-crescente-concava.jpg",
    "quarto crescente": FASES_DIR / "lua-quarto-crescente.jpg",
    "crescente gibosa": FASES_DIR / "lua-crescente-gibosa.jpg",
    "lua cheia": FASES_DIR / "lua-cheia.jpg",
    "minguante gibosa": FASES_DIR / "lua-minguante-gibosa.jpg",
    "quarto minguante": FASES_DIR / "lua-quarto-minguante.jpg",
    "minguante côncava": FASES_DIR / "lua-minguante-concava.jpg",
}

IMAGENS_CEU = {
    "BOM": (CEU_DIR / "ceu-limpo.jpg", "Céu limpo"),
    "REGULAR": (CEU_DIR / "ceu-parcial.jpg", "Parcialmente nublado"),
    "RUIM": (CEU_DIR / "ceu-nublado.jpg", "Céu encoberto"),
}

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
def _img_b64_cached(caminho: str, mtime: float) -> str:
    return base64.b64encode(Path(caminho).read_bytes()).decode("ascii")


def _img_b64(caminho: Path) -> str:
    return _img_b64_cached(str(caminho), caminho.stat().st_mtime)


def _injetar_estilo(em_conversa: bool) -> None:
    padding_inferior = "6.5rem" if em_conversa else "1rem"
    css = """<style>
        @import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@600;700&family=DM+Sans:wght@400;500;600&display=swap');

        html, body, [class*="css"] {
            font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            -webkit-font-smoothing: antialiased;
        }

        /* Fundo cinza escuro clean com bolinhas sutis e leve brilho */
        .stApp {
            background-color: #141414;
            background-image:
                radial-gradient(ellipse 60% 42% at 50% 82%, rgba(240, 180, 76, 0.08), transparent 72%),
                radial-gradient(rgba(255, 255, 255, 0.05) 1px, transparent 1px);
            background-size: 100% 100%, 20px 20px;
        }

        header[data-testid="stHeader"] { background: transparent; }
        [data-testid="stAppDeployButton"],
        [data-testid="stToolbarActions"],
        .stDeployButton,
        #MainMenu,
        footer {
            display: none !important;
            visibility: hidden !important;
        }

        .block-container {
            max-width: 680px;
            padding-top: 0.6rem;
            padding-bottom: __PADDING_INFERIOR__;
            position: relative;
            z-index: 3;
        }

        /* Top bar discreta */
        .topbar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding-bottom: 0.75rem;
            margin-bottom: 0.25rem;
        }
        .topbar-title {
            font-size: 0.88rem;
            font-weight: 500;
            color: #C8C8C8;
            letter-spacing: -0.01em;
        }
        .topbar-pill {
            font-size: 0.75rem;
            color: #9A9A9A;
            background: #1C1C1C;
            border: 1px solid #2A2A2A;
            border-radius: 6px;
            padding: 0.26rem 0.65rem;
        }

        /* Sidebar cinza escuro minimalista */
        section[data-testid="stSidebar"] {
            background-color: #0E0E0E;
            border-right: 1px solid #222222;
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.2rem;
        }
        .sidebar-brand {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 0.2rem 0.35rem 1rem 0.35rem;
        }
        .sidebar-brand img {
            width: 28px;
            height: 28px;
            object-fit: contain;
        }
        .sidebar-brand span {
            font-family: 'Bricolage Grotesque', 'DM Sans', sans-serif;
            font-weight: 700;
            font-size: 1.02rem;
            color: #F2F2F2;
            letter-spacing: -0.01em;
        }
        .sidebar-label {
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            color: #8E8E8E;
            padding: 0.85rem 0.45rem 0.35rem 0.45rem;
        }

        section[data-testid="stSidebar"] div[data-testid="stButton"] > button,
        section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] {
            background: transparent;
            border: 1px solid transparent;
            color: #BEBEBE;
            display: flex !important;
            justify-content: flex-start !important;
            text-align: left !important;
            padding: 0.44rem 0.55rem;
            border-radius: 6px;
            font-size: 0.86rem;
            font-weight: 400;
            min-height: 38px;
            transition: background 0.12s ease, color 0.12s ease;
        }
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button > div,
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button p {
            text-align: left !important;
            justify-content: flex-start !important;
            width: 100% !important;
        }
        section[data-testid="stSidebar"] div[data-testid="stButton"] > button:hover {
            background: #1B1B1B;
            color: #F5F5F5;
        }
        section[data-testid="stSidebar"] hr {
            border-color: #202020;
            margin: 1rem 0;
        }
        .sidebar-credit {
            font-size: 0.76rem;
            color: #8E8E8E;
            line-height: 1.45;
            padding: 0 0.45rem;
        }

        /* Título hero */
        .hero-title {
            font-family: 'Bricolage Grotesque', 'DM Sans', sans-serif;
            font-size: clamp(1.85rem, 3.8vw, 2.4rem);
            font-weight: 700;
            text-align: center;
            color: #F3F3F3;
            letter-spacing: -0.02em;
            line-height: 1.08;
            margin: 0.15rem 0 0.4rem 0;
        }
        .hero-sub {
            display: block;
            width: 100%;
            text-align: center !important;
            color: #9A9A9A;
            font-size: 0.88rem;
            line-height: 1.45;
            margin: 0 auto 0.9rem auto;
        }
        .hero-sub span {
            display: inline-block;
            max-width: 440px;
        }

        /* Formulário central clean */
        div[data-testid="stForm"] {
            background: rgba(24, 24, 24, 0.72);
            border: 1px solid #262626;
            border-radius: 10px;
            padding: 0.95rem 1.1rem 1rem 1.1rem;
        }

        div[data-testid="stTextInput"] input,
        div[data-testid="stSelectbox"] > div > div {
            background-color: #1E1E1E !important;
            border: 1px solid #2F2F2F !important;
            border-radius: 7px !important;
            color: #F2F2F2 !important;
            font-size: 0.88rem !important;
            min-height: 44px !important;
        }
        div[data-testid="stTextInput"] input::placeholder {
            color: #8E8E8E !important;
            opacity: 1 !important;
        }
        div[data-testid="stTextInput"] input:focus,
        div[data-testid="stSelectbox"] > div > div:focus-within {
            border-color: #F0B44C !important;
            outline: 2px solid rgba(240, 180, 76, 0.3) !important;
            outline-offset: 1px !important;
        }
        div[data-testid="stTextInput"] label,
        div[data-testid="stSelectbox"] label,
        div[data-testid="stRadio"] label {
            color: #B2B2B2 !important;
            font-size: 0.78rem !important;
            font-weight: 500 !important;
        }

        /* Radio horizontal responsivo */
        div[data-testid="stRadio"] div[role="radiogroup"] {
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
            width: 100%;
        }
        div[data-testid="stRadio"] div[role="radiogroup"] > label {
            flex: 1 1 130px;
            min-height: 44px;
            background: #1B1B1B;
            border: 1px solid #2D2D2D;
            border-radius: 7px;
            padding: 0.48rem 0.75rem;
            justify-content: center;
            cursor: pointer;
            font-size: 0.84rem !important;
            color: #B2B2B2 !important;
            transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
        }
        div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {
            background: #242424;
            border-color: #F0B44C;
            color: #F5F5F5 !important;
        }

        /* Botão principal */
        div[data-testid="stFormSubmitButton"] > button {
            background-color: #F0B44C;
            border: 1px solid #F0B44C;
            color: #141414;
            border-radius: 7px;
            min-height: 44px;
            font-weight: 600;
            font-size: 0.9rem;
            margin-top: 0.3rem;
            transition: background 0.15s ease;
        }
        div[data-testid="stFormSubmitButton"] > button:hover {
            background-color: #F6C367;
            border-color: #F6C367;
            color: #141414;
        }
        button:focus-visible {
            outline: 2px solid #F0B44C !important;
            outline-offset: 2px !important;
        }

        /* Chips de follow-up no chat */
        .followup-row div[data-testid="stButton"] > button {
            background: #1C1C1C;
            border: 1px solid #2D2D2D;
            color: #CCCCCC;
            border-radius: 7px;
            min-height: 38px;
            font-size: 0.82rem;
            font-weight: 500;
        }
        .followup-row div[data-testid="stButton"] > button:hover {
            border-color: #F0B44C;
            color: #F5F5F5;
        }

        /* Ilustração centralizada com o formulário, expandida além dos 680px e rente ao rodapé */
        .hero-art {
            width: min(940px, 82vw);
            position: relative;
            left: 50%;
            transform: translateX(-50%);
            margin-top: 0.4rem;
            margin-bottom: -1.5rem;
            display: flex;
            justify-content: center;
            align-items: flex-end;
            pointer-events: none;
            z-index: 1;
        }
        .hero-art::before {
            content: "";
            position: absolute;
            width: 580px;
            height: 200px;
            bottom: 0;
            background: radial-gradient(ellipse at bottom, rgba(240, 180, 76, 0.14) 0%, transparent 72%);
            filter: blur(28px);
            pointer-events: none;
        }
        .hero-art img {
            width: 100%;
            height: auto;
            display: block;
            position: relative;
            filter: drop-shadow(0 -10px 28px rgba(0, 0, 0, 0.55));
        }
        @media (max-width: 900px) {
            .hero-art {
                width: 96vw;
            }
        }

        /* Chat minimalista cinza escuro */
        div[data-testid="stChatMessage"] {
            background-color: #1A1A1A;
            border: 1px solid #272727;
            border-radius: 10px;
            padding: 0.95rem 1.1rem;
            margin-bottom: 0.7rem;
        }
        div[data-testid="stExpander"] {
            background-color: #161616;
            border: 1px solid #272727;
            border-radius: 8px;
        }
        div[data-testid="stChatInput"] {
            background-color: #1B1B1B;
            border-radius: 10px;
        }
        .fonte-bloco {
            font-size: 0.82rem;
            color: #B8B8B8;
            line-height: 1.5;
            padding: 0.45rem 0.65rem;
            background: #121212;
            border: 1px solid #272727;
            border-radius: 6px;
            margin-bottom: 0.65rem;
            white-space: pre-wrap;
        }

        /* Cards visuais padronizados (Lua e Nuvens) */
        .visual-cards {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
            gap: 0.7rem;
            margin: 0.15rem 0 0.95rem 0;
        }
        .visual-card {
            display: flex;
            align-items: center;
            gap: 0.85rem;
            background: #141414;
            border: 1px solid #2A2A2A;
            border-radius: 10px;
            padding: 0.65rem;
        }
        .visual-card img {
            width: 82px;
            height: 82px;
            flex-shrink: 0;
            border-radius: 8px;
            object-fit: cover;
            border: 1px solid #2D2D2D;
            background: #181818;
        }
        .visual-card-meta {
            min-width: 0;
        }
        .visual-card-kicker {
            font-size: 0.68rem;
            font-weight: 600;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            color: #9A9A9A;
            margin-bottom: 0.18rem;
        }
        .visual-card-title {
            font-family: 'Bricolage Grotesque', 'DM Sans', sans-serif;
            font-size: 0.96rem;
            font-weight: 700;
            color: #F3F3F3;
            line-height: 1.2;
            margin-bottom: 0.22rem;
        }
        .visual-card-sub {
            font-size: 0.78rem;
            color: #B0B0B0;
            line-height: 1.35;
        }
        </style>""".replace("__PADDING_INFERIOR__", padding_inferior)
    st.markdown(css, unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def obter_agente():
    return criar_agente()


def _formatar_args(args: dict) -> str:
    if not args:
        return "Sem parâmetros adicionais"
    return " · ".join(f"{k}: {v}" for k, v in args.items())


def _card_lua(resultado: str) -> dict | None:
    m = re.search(r"Lua em (\d{2}/\d{2}/\d{4}):\s*([^,]+),\s*(\d+)% iluminada", resultado)
    if not m:
        return None
    data_str, fase, ilum = m.group(1), m.group(2).strip(), m.group(3)
    img_path = IMAGENS_LUA.get(fase.lower())
    if not img_path or not img_path.exists():
        return None
    cheia = re.search(r"Próxima Lua Cheia:\s*(\d{2}/\d{2})", resultado)
    nova = re.search(r"Próxima Lua Nova:\s*(\d{2}/\d{2})", resultado)
    extras = []
    if cheia:
        extras.append(f"Cheia {cheia.group(1)}")
    if nova:
        extras.append(f"Nova {nova.group(1)}")
    sub = " · ".join(extras) if extras else f"Data: {data_str}"
    return {
        "kicker": "Fase da Lua",
        "titulo": f"{fase} · {ilum}%",
        "sub": sub,
        "img": img_path,
        "alt": f"Lua na fase {fase}",
    }


def _card_ceu(resultado: str) -> dict | None:
    av = re.search(r"Avaliação:\s*(BOM|REGULAR|RUIM)", resultado)
    if not av:
        return None
    nivel = av.group(1)
    img_path, rotulo = IMAGENS_CEU[nivel]
    if not img_path.exists():
        return None
    nuv = re.search(r"Cobertura média de nuvens:\s*(\d+)%", resultado)
    melhor = re.search(r"Horário mais limpo:\s*([^\n(]+)", resultado)
    partes = []
    if nuv:
        partes.append(f"{nuv.group(1)}% nuvens")
    if melhor:
        partes.append(f"Melhor: {melhor.group(1).strip()}")
    return {
        "kicker": "Condição do céu",
        "titulo": rotulo,
        "sub": " · ".join(partes) if partes else "Previsão noturna",
        "img": img_path,
        "alt": rotulo,
    }


def mostrar_cards_visuais(ferramentas: list[dict]) -> None:
    if not ferramentas:
        return
    card_ceu = None
    card_lua = None
    for f in ferramentas:
        res = f.get("resultado") or ""
        if not res or res.startswith("ERRO"):
            continue
        if f.get("nome") == "previsao_noite" and card_ceu is None:
            card_ceu = _card_ceu(res)
        elif f.get("nome") == "fase_da_lua" and card_lua is None:
            card_lua = _card_lua(res)

    cards = [c for c in (card_ceu, card_lua) if c]
    if not cards:
        return

    blocos = []
    for c in cards:
        b64 = _img_b64(c["img"])
        blocos.append(
            '<div class="visual-card">'
            f'<img src="data:image/jpeg;base64,{b64}" alt="{html.escape(c["alt"])}">'
            '<div class="visual-card-meta">'
            f'<div class="visual-card-kicker">{html.escape(c["kicker"])}</div>'
            f'<div class="visual-card-title">{html.escape(c["titulo"])}</div>'
            f'<div class="visual-card-sub">{html.escape(c["sub"])}</div>'
            "</div>"
            "</div>"
        )
    st.markdown(f'<div class="visual-cards">{"".join(blocos)}</div>', unsafe_allow_html=True)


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
        '<div class="hero-sub"><span>Confira cobertura de nuvens, fase da Lua e planetas visíveis em qualquer cidade antes de sair.</span></div>',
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

    # Caixa de mensagem livre posicionada acima da imagem do gato
    with st.form("pergunta_livre", border=False):
        c_msg, c_btn = st.columns([5, 1])
        with c_msg:
            msg_direta = st.text_input(
                "Mensagem livre",
                placeholder="Ou pergunte direto ao AstroGuia...",
                label_visibility="collapsed",
                key="input_livre",
            )
        with c_btn:
            enviar_msg = st.form_submit_button("Enviar", use_container_width=True)

    if enviar_msg and msg_direta.strip():
        st.session_state.pergunta_pendente = msg_direta.strip()
        st.rerun()

    if HERO_PATH.exists():
        st.markdown(
            f'<div class="hero-art"><img src="data:image/png;base64,{_img_b64(HERO_PATH)}" alt="Gato Astrólogo"></div>',
            unsafe_allow_html=True,
        )
else:
    pergunta_chat = st.chat_input("Pergunte sobre o céu de qualquer cidade...")
    if pergunta_chat:
        st.session_state.pergunta_pendente = pergunta_chat

    for m in st.session_state.mensagens:
        with st.chat_message(m["role"], avatar=avatar_usuario if m["role"] == "user" else avatar_assistente):
            if m["role"] == "assistant":
                mostrar_cards_visuais(m.get("ferramentas", []))
            st.markdown(m["content"])
            mostrar_ferramentas(m.get("ferramentas", []))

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
                mostrar_cards_visuais(ferramentas)
                st.markdown(texto)
                mostrar_ferramentas(ferramentas)

        if not erro_consulta:
            st.session_state.mensagens.append({"role": "user", "content": pergunta})
            st.session_state.mensagens.append({"role": "assistant", "content": texto, "ferramentas": ferramentas})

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
