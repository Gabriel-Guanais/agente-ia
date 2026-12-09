"""Interface Streamlit do AstroGuia.

Execução local:  streamlit run app.py
"""

import json

import streamlit as st

from agent import ConfiguracaoError, conversar, criar_agente, nome_modelo

st.set_page_config(page_title="AstroGuia - Vale a pena olhar o céu hoje?", page_icon="🔭", layout="centered")

EXEMPLOS = [
    "Vale a pena olhar o céu hoje na Chapada dos Guimarães?",
    "Quais planetas consigo ver hoje às 20h em Cuiabá?",
    "Qual a melhor noite dos próximos dias para ver a Via Láctea em Nobres?",
    "Em que fase está a Lua hoje?",
]

ROTULOS_TOOLS = {
    "localizar_cidade": "📍 Localizar cidade",
    "previsao_noite": "☁️ Previsão da noite",
    "fase_da_lua": "🌙 Fase da Lua",
    "planetas_visiveis": "🪐 Planetas visíveis",
}

st.markdown(
    """<style>
    .stApp { background: radial-gradient(ellipse at top, #1A2150 0%, #0E1330 60%, #070A1C 100%); }
    h1 { letter-spacing: .5px; }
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


with st.sidebar:
    st.title("🔭 AstroGuia")
    st.write("Diz se vale a pena olhar para o céu, o que ver e para onde apontar os olhos.")
    st.subheader("Experimente")
    for i, ex in enumerate(EXEMPLOS):
        if st.button(ex, key=f"ex{i}", use_container_width=True):
            st.session_state.pergunta_pendente = ex
    st.divider()
    if st.button("🗑️ Nova conversa", use_container_width=True):
        st.session_state.mensagens = []
        st.rerun()
    st.caption(f"Modelo: `{nome_modelo()}`")
    st.caption("Dados: Open-Meteo (clima) e cálculos astronômicos com a biblioteca ephem.")

st.title("Vale a pena olhar o céu hoje? ✨")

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

if not st.session_state.mensagens:
    st.info(
        "Me diga **onde** você está (e, se quiser, **quando**). Eu confiro as **nuvens**, a **Lua** "
        "e os **planetas** e te digo se a noite vale a pena. 🌌"
    )

for m in st.session_state.mensagens:
    with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "🔭"):
        st.markdown(m["content"])
        mostrar_ferramentas(m.get("ferramentas", []))

pergunta = st.chat_input("Ex.: vale a pena olhar o céu amanhã em Cuiabá?")
if not pergunta:
    pergunta = st.session_state.pop("pergunta_pendente", None)

if pergunta:
    with st.chat_message("user", avatar="🧑"):
        st.markdown(pergunta)

    with st.chat_message("assistant", avatar="🔭"):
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
