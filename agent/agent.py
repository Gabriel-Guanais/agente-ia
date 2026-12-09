"""Criação e execução do agente AstroGuia com LangChain."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from .prompts import SYSTEM_PROMPT
from .tools import TODAS_AS_TOOLS, data_hoje

load_dotenv()

# Modelo padrão: Groq (gratuito e rápido). Pode ser trocado pela variável LLM_MODEL,
# no formato "provedor:modelo", por exemplo:
#   groq:llama-3.3-70b-versatile | openai:gpt-4o-mini | google_genai:gemini-2.5-flash
MODELO_PADRAO = "groq:llama-3.3-70b-versatile"

CHAVES_POR_PROVEDOR = {
    "groq": "GROQ_API_KEY",
    "openai": "OPENAI_API_KEY",
    "google_genai": "GOOGLE_API_KEY",
}

LIMITE_PASSOS = 15  # evita laços infinitos de chamadas de ferramentas


class ConfiguracaoError(RuntimeError):
    """Erro de configuração (ex.: chave de API ausente)."""


def nome_modelo() -> str:
    return os.getenv("LLM_MODEL", MODELO_PADRAO)


def verificar_configuracao() -> None:
    provedor = nome_modelo().split(":", 1)[0]
    chave = CHAVES_POR_PROVEDOR.get(provedor)
    if chave and not os.getenv(chave):
        raise ConfiguracaoError(
            f"A variável de ambiente {chave} não está definida. "
            f"Crie um arquivo .env (veja .env.example) ou configure-a no Render."
        )


def criar_agente(modelo: BaseChatModel | None = None):
    """Monta o agente. Aceita um modelo pronto (útil em testes)."""
    if modelo is None:
        verificar_configuracao()
        modelo = init_chat_model(nome_modelo(), temperature=0.1, timeout=60, max_retries=2)
    return create_agent(
        model=modelo,
        tools=TODAS_AS_TOOLS,
        system_prompt=SYSTEM_PROMPT.format(data_hoje=data_hoje()),
        name="astroguia",
    )


@dataclass
class RespostaAgente:
    texto: str
    ferramentas_usadas: list[dict] = field(default_factory=list)


def conversar(agente, historico: list[dict], pergunta: str) -> RespostaAgente:
    """Envia a pergunta com o histórico e devolve a resposta + ferramentas chamadas.

    historico: lista de {"role": "user"|"assistant", "content": str}
    """
    mensagens = []
    for m in historico[-20:]:  # janela de contexto: últimas 20 mensagens
        cls = HumanMessage if m["role"] == "user" else AIMessage
        mensagens.append(cls(content=m["content"]))
    mensagens.append(HumanMessage(content=pergunta))
    n_inicial = len(mensagens)

    resultado = agente.invoke({"messages": mensagens}, config={"recursion_limit": LIMITE_PASSOS * 2})
    novas = resultado["messages"][n_inicial:]

    # Pareia cada chamada de ferramenta com o seu resultado, para exibir na interface
    chamadas: dict[str, dict] = {}
    for msg in novas:
        if isinstance(msg, AIMessage):
            for tc in msg.tool_calls or []:
                chamadas[tc["id"]] = {"nome": tc["name"], "argumentos": tc["args"], "resultado": None}
        elif isinstance(msg, ToolMessage) and msg.tool_call_id in chamadas:
            chamadas[msg.tool_call_id]["resultado"] = msg.content

    final = next((m for m in reversed(novas) if isinstance(m, AIMessage) and not m.tool_calls), None)
    texto = _texto(final.content) if final else ""
    if not texto.strip():
        texto = "Desculpe, não consegui concluir a resposta. Pode reformular a pergunta?"
    return RespostaAgente(texto=texto, ferramentas_usadas=list(chamadas.values()))


def _texto(conteudo) -> str:
    """Alguns provedores devolvem o conteúdo como lista de blocos."""
    if isinstance(conteudo, str):
        return conteudo
    partes = []
    for bloco in conteudo:
        if isinstance(bloco, str):
            partes.append(bloco)
        elif isinstance(bloco, dict) and bloco.get("type") == "text":
            partes.append(bloco.get("text", ""))
    return "".join(partes)
