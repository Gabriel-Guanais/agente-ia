"""Ferramentas (tools) do AstroGuia.

1. localizar_cidade   -> coordenadas e fuso horário de uma cidade (Open-Meteo Geocoding)
2. previsao_noite     -> nuvens e chuva durante a noite (Open-Meteo Forecast)
3. fase_da_lua        -> fase, iluminação e próximas luas cheia/nova (cálculo local, ephem)
4. planetas_visiveis  -> planetas acima do horizonte, direção e brilho (cálculo local, ephem)

As posições astronômicas são calculadas com a biblioteca ephem (precisa e offline);
o LLM nunca "chuta" posições ou fases. Erros viram mensagens "ERRO: ..." que o agente explica.
"""

from __future__ import annotations

import functools
import math
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import ephem
import requests
from langchain_core.tools import tool

HTTP_TIMEOUT = 10

PLANETAS = {
    "Mercúrio": ephem.Mercury,
    "Vênus": ephem.Venus,
    "Marte": ephem.Mars,
    "Júpiter": ephem.Jupiter,
    "Saturno": ephem.Saturn,
}
DIRECOES = ["Norte", "Nordeste", "Leste", "Sudeste", "Sul", "Sudoeste", "Oeste", "Noroeste"]


def _seguro(func):
    """Transforma qualquer falha em uma mensagem que o agente consegue explicar."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except ValueError as e:
            return f"ERRO: dados inválidos - {e}"
        except requests.Timeout:
            return "ERRO: o serviço de previsão demorou demais. Tente novamente em instantes."
        except requests.RequestException as e:
            return f"ERRO: não foi possível acessar o serviço externo ({type(e).__name__})."
        except Exception as e:  # noqa: BLE001
            return f"ERRO inesperado: {type(e).__name__}: {e}"

    return wrapper


# ---------------------------------------------------------------- utilitários
def _validar_coords(latitude: float, longitude: float) -> None:
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError("latitude deve estar entre -90 e 90 e longitude entre -180 e 180")


def _fuso(nome: str) -> ZoneInfo:
    try:
        return ZoneInfo(nome)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError(f"fuso horário '{nome}' desconhecido (ex.: America/Cuiaba)") from None


def _data(texto: str | None, fuso: ZoneInfo) -> date:
    if not texto:
        return datetime.now(fuso).date()
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise ValueError("data deve estar no formato AAAA-MM-DD") from None


def direcao_cardeal(azimute_graus: float) -> str:
    return DIRECOES[int((azimute_graus % 360 + 22.5) // 45) % 8]


def _observador(latitude: float, longitude: float, quando_utc: datetime) -> ephem.Observer:
    obs = ephem.Observer()
    obs.lat, obs.lon = str(latitude), str(longitude)
    obs.date = ephem.Date(quando_utc.replace(tzinfo=None))
    obs.pressure = 0  # sem refração: resultados mais previsíveis
    return obs


def _local(d: ephem.Date, fuso: ZoneInfo) -> datetime:
    return ephem.Date(d).datetime().replace(tzinfo=ZoneInfo("UTC")).astimezone(fuso)


# ------------------------------------------------------- 1. localizar cidade
@tool
@_seguro
def localizar_cidade(nome: str) -> str:
    """Encontra latitude, longitude e fuso horário de uma cidade ou local.

    Use SEMPRE primeiro, quando o usuário citar um lugar pelo nome, pois as outras
    ferramentas precisam das coordenadas e do fuso.

    Args:
        nome: nome da cidade ou local (ex.: "Chapada dos Guimarães", "Cuiabá", "Lisboa").
    """
    nome = nome.strip()
    if len(nome) < 2:
        raise ValueError("informe o nome de uma cidade")
    resp = requests.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": nome, "count": 3, "language": "pt", "format": "json"},
        timeout=HTTP_TIMEOUT,
    )
    resp.raise_for_status()
    resultados = resp.json().get("results") or []
    if not resultados:
        return f"ERRO: não encontrei nenhum local chamado '{nome}'. Peça ao usuário para conferir o nome."
    linhas = []
    for r in resultados:
        regiao = ", ".join(x for x in (r.get("admin1"), r.get("country")) if x)
        linhas.append(
            f"- {r['name']} ({regiao}): latitude {r['latitude']}, longitude {r['longitude']}, "
            f"fuso {r.get('timezone', 'UTC')}, altitude {r.get('elevation', '?')} m"
        )
    return "Locais encontrados (o primeiro é o mais provável):\n" + "\n".join(linhas)


# --------------------------------------------------------- 2. previsão noite
def avaliar_ceu(nuvens_medias: float, chuva_max: float) -> str:
    if chuva_max >= 60 or nuvens_medias >= 75:
        return "RUIM - céu provavelmente encoberto ou com chuva"
    if nuvens_medias >= 40 or chuva_max >= 30:
        return "REGULAR - haverá aberturas, mas com nuvens"
    return "BOM - céu predominantemente limpo"


@tool
@_seguro
def previsao_noite(latitude: float, longitude: float, fuso_horario: str, data: str | None = None) -> str:
    """Previsão de nuvens e chuva para a noite (19h às 4h) em um local.

    Use para saber se o céu estará limpo para observar estrelas.
    Previsão disponível para hoje e os próximos 14 dias.

    Args:
        latitude: latitude do local (obtida com localizar_cidade).
        longitude: longitude do local.
        fuso_horario: fuso horário IANA (ex.: "America/Cuiaba").
        data: noite desejada no formato AAAA-MM-DD (padrão: hoje).
    """
    _validar_coords(latitude, longitude)
    fuso = _fuso(fuso_horario)
    dia = _data(data, fuso)
    hoje = datetime.now(fuso).date()
    if not 0 <= (dia - hoje).days <= 14:
        raise ValueError("a previsão só está disponível de hoje até 14 dias à frente")

    resp = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": latitude,
            "longitude": longitude,
            "hourly": "cloud_cover,precipitation_probability",
            "timezone": fuso_horario,
            "start_date": dia.isoformat(),
            "end_date": (dia + timedelta(days=1)).isoformat(),
        },
        timeout=HTTP_TIMEOUT,
    )
    resp.raise_for_status()
    h = resp.json()["hourly"]
    inicio = datetime.combine(dia, time(19))
    fim = datetime.combine(dia + timedelta(days=1), time(4))
    noite = [
        (datetime.fromisoformat(t), nuv, chv)
        for t, nuv, chv in zip(h["time"], h["cloud_cover"], h["precipitation_probability"])
        if inicio <= datetime.fromisoformat(t) <= fim and nuv is not None
    ]
    if not noite:
        return "ERRO: o serviço não retornou previsão para essa noite."

    nuvens = sum(n for _, n, _ in noite) / len(noite)
    chuva = max((c or 0) for _, _, c in noite)
    melhor = min(noite, key=lambda x: (x[1], x[2] or 0))
    resumo = ", ".join(f"{t:%Hh}: {n}%" for t, n, _ in noite[::3])
    return (
        f"Noite de {dia:%d/%m/%Y} (19h-4h, horário local):\n"
        f"- Cobertura média de nuvens: {nuvens:.0f}%\n"
        f"- Maior chance de chuva: {chuva}%\n"
        f"- Horário mais limpo: {melhor[0]:%Hh} ({melhor[1]}% de nuvens)\n"
        f"- Nuvens ao longo da noite: {resumo}\n"
        f"- Avaliação: {avaliar_ceu(nuvens, chuva)}\n"
        "Fonte: Open-Meteo."
    )


# ------------------------------------------------------------- 3. fase da lua
def calcular_lua(dia: date) -> dict:
    quando = ephem.Date(datetime.combine(dia, time(23)))  # ~noite no Brasil (UTC)
    lua = ephem.Moon(quando)
    ilum = lua.phase  # % iluminado
    prox_cheia = ephem.next_full_moon(quando)
    prox_nova = ephem.next_new_moon(quando)
    crescente = prox_cheia < prox_nova
    if ilum < 3:
        fase = "Lua Nova"
    elif ilum > 97:
        fase = "Lua Cheia"
    elif 40 <= ilum <= 60:
        fase = "Quarto Crescente" if crescente else "Quarto Minguante"
    else:
        fase = ("Crescente" if crescente else "Minguante") + (" côncava" if ilum < 50 else " gibosa")
    if ilum < 25:
        impacto = "pouca interferência: ótimo para ver estrelas e a Via Láctea"
    elif ilum < 60:
        impacto = "interferência moderada: estrelas brilhantes e planetas ficam bem visíveis"
    else:
        impacto = "muita luz da Lua: a Via Láctea e objetos fracos ficam apagados"
    return {
        "fase": fase,
        "iluminacao": ilum,
        "impacto": impacto,
        "proxima_cheia": ephem.Date(prox_cheia).datetime().date(),
        "proxima_nova": ephem.Date(prox_nova).datetime().date(),
    }


@tool
@_seguro
def fase_da_lua(data: str | None = None) -> str:
    """Informa a fase da Lua, sua iluminação e o impacto na observação do céu.

    A luz da Lua cheia "apaga" estrelas fracas e a Via Láctea; Lua nova é o ideal.

    Args:
        data: data no formato AAAA-MM-DD (padrão: hoje).
    """
    dia = _data(data, ZoneInfo("America/Sao_Paulo"))
    r = calcular_lua(dia)
    return (
        f"Lua em {dia:%d/%m/%Y}: {r['fase']}, {r['iluminacao']:.0f}% iluminada.\n"
        f"- Impacto: {r['impacto']}\n"
        f"- Próxima Lua Cheia: {r['proxima_cheia']:%d/%m/%Y}\n"
        f"- Próxima Lua Nova: {r['proxima_nova']:%d/%m/%Y}"
    )


# ------------------------------------------------------ 4. planetas visíveis
def calcular_planetas(latitude: float, longitude: float, fuso: ZoneInfo, dia: date, hora: int) -> dict:
    local = datetime.combine(dia, time(hora), tzinfo=fuso)
    obs = _observador(latitude, longitude, local.astimezone(ZoneInfo("UTC")))

    sol = ephem.Sun(obs)
    alt_sol = math.degrees(sol.alt)

    # pôr do sol do dia e nascer seguinte, a partir do meio-dia local
    meio_dia = datetime.combine(dia, time(12), tzinfo=fuso).astimezone(ZoneInfo("UTC"))
    obs_sol = _observador(latitude, longitude, meio_dia)
    obs_sol.horizon = "-0:34"
    try:
        por = _local(obs_sol.next_setting(ephem.Sun()), fuso)
        nascer = _local(obs_sol.next_rising(ephem.Sun()), fuso)
    except (ephem.AlwaysUpError, ephem.NeverUpError):
        por = nascer = None

    planetas = []
    for nome, classe in PLANETAS.items():
        p = classe(obs)
        alt = math.degrees(p.alt)
        planetas.append({
            "nome": nome,
            "altitude": alt,
            "direcao": direcao_cardeal(math.degrees(p.az)),
            "magnitude": float(p.mag),
            "visivel": alt >= 10,
        })
    planetas.sort(key=lambda x: x["magnitude"])  # mais brilhantes primeiro
    return {"alt_sol": alt_sol, "por_do_sol": por, "nascer_do_sol": nascer, "planetas": planetas, "local": local}


@tool
@_seguro
def planetas_visiveis(
    latitude: float, longitude: float, fuso_horario: str, data: str | None = None, hora: int = 21
) -> str:
    """Calcula quais planetas estarão visíveis no céu, em que direção olhar e o quão brilhantes são.

    Também informa os horários do pôr e do nascer do Sol.

    Args:
        latitude: latitude do local (obtida com localizar_cidade).
        longitude: longitude do local.
        fuso_horario: fuso horário IANA (ex.: "America/Cuiaba").
        data: data no formato AAAA-MM-DD (padrão: hoje).
        hora: hora local da observação, de 0 a 23 (padrão: 21).
    """
    _validar_coords(latitude, longitude)
    if not 0 <= hora <= 23:
        raise ValueError("hora deve estar entre 0 e 23")
    fuso = _fuso(fuso_horario)
    dia = _data(data, fuso)
    r = calcular_planetas(latitude, longitude, fuso, dia, hora)

    linhas = [f"Céu em {r['local']:%d/%m/%Y às %Hh} (horário local):"]
    if r["por_do_sol"]:
        linhas.append(f"- Pôr do Sol: {r['por_do_sol']:%H:%M} | Nascer do Sol seguinte: {r['nascer_do_sol']:%H:%M}")
    if r["alt_sol"] > -6:
        linhas.append("- ATENÇÃO: nesse horário ainda está claro (Sol pouco abaixo ou acima do horizonte).")
    visiveis = [p for p in r["planetas"] if p["visivel"]]
    if visiveis:
        linhas.append("Planetas visíveis (do mais brilhante ao menos brilhante):")
        for p in visiveis:
            olho = "a olho nu" if p["magnitude"] < 5.5 else "precisa de binóculo"
            linhas.append(
                f"- {p['nome']}: olhe para o {p['direcao']}, {p['altitude']:.0f}° acima do horizonte, "
                f"magnitude {p['magnitude']:.1f} ({olho})"
            )
    else:
        linhas.append("Nenhum planeta acima de 10° do horizonte nesse horário.")
    abaixo = [p["nome"] for p in r["planetas"] if not p["visivel"]]
    if abaixo:
        linhas.append(f"Abaixo do horizonte ou muito baixos: {', '.join(abaixo)}.")
    linhas.append("Dica: altitude 90° = bem em cima da cabeça; magnitude menor = mais brilhante.")
    return "\n".join(linhas)


TODAS_AS_TOOLS = [localizar_cidade, previsao_noite, fase_da_lua, planetas_visiveis]


def data_hoje() -> str:
    return datetime.now(ZoneInfo("America/Cuiaba")).strftime("%d/%m/%Y")
