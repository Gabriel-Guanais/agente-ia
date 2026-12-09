"""Fluxo completo do agente com um LLM falso (roteiro fixo), sem chave de API."""

from unittest.mock import MagicMock, patch

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import conversar, criar_agente


class FakeComTools(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def _resposta(json_data):
    r = MagicMock()
    r.json.return_value = json_data
    r.raise_for_status.return_value = None
    return r


@patch("agent.tools.requests.get")
def test_agente_encadeia_ferramentas(mock_get):
    mock_get.return_value = _resposta({"results": [{
        "name": "Cuiabá", "latitude": -15.6, "longitude": -56.1, "timezone": "America/Cuiaba",
    }]})
    roteiro = iter([
        AIMessage(content="", tool_calls=[{"name": "localizar_cidade", "args": {"nome": "Cuiabá"}, "id": "a"}]),
        AIMessage(content="", tool_calls=[
            {"name": "fase_da_lua", "args": {}, "id": "b"},
            {"name": "planetas_visiveis", "args": {"latitude": -15.6, "longitude": -56.1, "fuso_horario": "America/Cuiaba"}, "id": "c"},
        ]),
        AIMessage(content="🌟 Nota 9/10: vale muito a pena!"),
    ])
    agente = criar_agente(modelo=FakeComTools(messages=roteiro))
    r = conversar(agente, [], "Vale a pena olhar o céu hoje em Cuiabá?")

    assert r.texto.startswith("🌟")
    assert [f["nome"] for f in r.ferramentas_usadas] == ["localizar_cidade", "fase_da_lua", "planetas_visiveis"]
    assert "Lua em" in r.ferramentas_usadas[1]["resultado"]
    assert "Pôr do Sol" in r.ferramentas_usadas[2]["resultado"]


def test_agente_recebe_erro_da_ferramenta():
    roteiro = iter([
        AIMessage(content="", tool_calls=[{"name": "fase_da_lua", "args": {"data": "amanhã"}, "id": "x"}]),
        AIMessage(content="Desculpe, preciso da data no formato certo."),
    ])
    agente = criar_agente(modelo=FakeComTools(messages=roteiro))
    r = conversar(agente, [], "lua amanhã")
    assert r.ferramentas_usadas[0]["resultado"].startswith("ERRO")
    assert "Desculpe" in r.texto
