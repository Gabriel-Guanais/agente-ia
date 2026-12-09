"""Testes das ferramentas (sem internet: as APIs são simuladas)."""

from datetime import date, datetime, timedelta
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import pytest
import requests

from agent.tools import (
    avaliar_ceu,
    calcular_lua,
    calcular_planetas,
    direcao_cardeal,
    fase_da_lua,
    localizar_cidade,
    planetas_visiveis,
    previsao_noite,
)

CUIABA = ZoneInfo("America/Cuiaba")


def _resposta(json_data):
    r = MagicMock()
    r.json.return_value = json_data
    r.raise_for_status.return_value = None
    return r


# ---------- cálculos astronômicos ----------
@pytest.mark.parametrize("az,esperado", [(0, "Norte"), (44, "Nordeste"), (90, "Leste"), (180, "Sul"), (270, "Oeste"), (350, "Norte")])
def test_direcao_cardeal(az, esperado):
    assert direcao_cardeal(az) == esperado


def test_lua_cheia_conhecida():
    # Lua cheia de 15/09/2024 (eclipse parcial em 17-18/09/2024 ocorreu na Lua cheia)
    assert calcular_lua(date(2024, 9, 17))["iluminacao"] > 97


def test_lua_nova_conhecida():
    # Eclipse solar anular de 02/10/2024 ocorreu na Lua nova
    r = calcular_lua(date(2024, 10, 2))
    assert r["iluminacao"] < 3 and r["fase"] == "Lua Nova"


def test_por_do_sol_cuiaba_plausivel():
    r = calcular_planetas(-15.6, -56.1, CUIABA, date(2026, 12, 7), 21)
    assert 17 <= r["por_do_sol"].hour <= 19
    assert 4 <= r["nascer_do_sol"].hour <= 6
    assert r["alt_sol"] < -18  # 21h já é noite fechada


def test_meio_dia_avisa_que_esta_claro():
    saida = planetas_visiveis.invoke({"latitude": -15.6, "longitude": -56.1, "fuso_horario": "America/Cuiaba", "hora": 12})
    assert "ainda está claro" in saida


@pytest.mark.parametrize("nuvens,chuva,esperado", [(10, 0, "BOM"), (50, 10, "REGULAR"), (90, 20, "RUIM"), (20, 70, "RUIM")])
def test_avaliar_ceu(nuvens, chuva, esperado):
    assert avaliar_ceu(nuvens, chuva).startswith(esperado)


# ---------- erros de entrada ----------
@pytest.mark.parametrize(
    "tool,args",
    [
        (planetas_visiveis, {"latitude": 200, "longitude": 0, "fuso_horario": "America/Cuiaba"}),
        (planetas_visiveis, {"latitude": 0, "longitude": 0, "fuso_horario": "Lua/Base"}),
        (planetas_visiveis, {"latitude": 0, "longitude": 0, "fuso_horario": "UTC", "hora": 30}),
        (fase_da_lua, {"data": "07/12/2026"}),
        (previsao_noite, {"latitude": 0, "longitude": 0, "fuso_horario": "UTC", "data": "2020-01-01"}),
        (localizar_cidade, {"nome": " "}),
    ],
)
def test_entradas_invalidas_retornam_erro(tool, args):
    assert tool.invoke(args).startswith("ERRO")


# ---------- APIs simuladas ----------
@patch("agent.tools.requests.get")
def test_localizar_cidade(mock_get):
    mock_get.return_value = _resposta({"results": [{
        "name": "Chapada dos Guimarães", "latitude": -15.46056, "longitude": -55.74972,
        "timezone": "America/Cuiaba", "admin1": "Mato Grosso", "country": "Brasil", "elevation": 827.0,
    }]})
    saida = localizar_cidade.invoke({"nome": "Chapada dos Guimarães"})
    assert "-15.46056" in saida and "America/Cuiaba" in saida


@patch("agent.tools.requests.get")
def test_cidade_inexistente(mock_get):
    mock_get.return_value = _resposta({"generationtime_ms": 0.1})
    assert localizar_cidade.invoke({"nome": "Xyzlândia"}).startswith("ERRO")


@patch("agent.tools.requests.get")
def test_previsao_noite_limpa(mock_get):
    hoje = datetime.now(CUIABA).date()
    horas = [datetime.combine(hoje, datetime.min.time()) + timedelta(hours=i) for i in range(48)]
    mock_get.return_value = _resposta({"hourly": {
        "time": [h.strftime("%Y-%m-%dT%H:%M") for h in horas],
        "cloud_cover": [80] * 19 + [5] * 29,   # nublado de dia, limpo à noite
        "precipitation_probability": [0] * 48,
    }})
    saida = previsao_noite.invoke({"latitude": -15.6, "longitude": -56.1, "fuso_horario": "America/Cuiaba"})
    assert "BOM" in saida and "Cobertura média de nuvens: 5%" in saida


@patch("agent.tools.requests.get", side_effect=requests.Timeout())
def test_previsao_timeout(mock_get):
    assert "demorou demais" in previsao_noite.invoke({"latitude": 0, "longitude": 0, "fuso_horario": "UTC"})
