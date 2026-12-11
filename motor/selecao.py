"""Seleção das ofertas: histórico de preços, filtros, pontuação e cota por nicho."""
import math
import re
import statistics
import unicodedata
from datetime import datetime, timedelta, timezone

from config import FILTROS, PESO_NICHO, DIAS_HISTORICO


def agora() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def ler_iso(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


# ---------- Histórico de preços ----------

def registrar_preco(historico: dict, item_id: str, preco: float, quando: datetime) -> None:
    """Guarda no máximo um preço por dia por item (o menor do dia)."""
    dia = quando.strftime("%Y-%m-%d")
    pontos = historico.setdefault(item_id, [])
    if pontos and pontos[-1][0] == dia:
        pontos[-1][1] = min(pontos[-1][1], preco)
    else:
        pontos.append([dia, preco])


def limpar_historico(historico: dict, quando: datetime) -> None:
    limite = (quando - timedelta(days=DIAS_HISTORICO)).strftime("%Y-%m-%d")
    for k in list(historico):
        historico[k] = [p for p in historico[k] if p[0] >= limite]
        if not historico[k]:
            del historico[k]


def queda_real(historico: dict, item_id: str, preco: float, hoje: str) -> float | None:
    """% abaixo da mediana dos dias anteriores. None se ainda não há histórico suficiente (3+ dias)."""
    anteriores = [p[1] for p in historico.get(item_id, []) if p[0] < hoje]
    if len(anteriores) < 3:
        return None
    mediana = statistics.median(anteriores)
    if mediana <= 0:
        return None
    return round((1 - preco / mediana) * 100, 1)


# ---------- Filtros e pontuação ----------

def passa_filtros(o: dict) -> bool:
    f = FILTROS
    return (
        o["desconto"] >= f["desconto_min"]
        and o["nota"] >= f["nota_min"]
        and o["vendas"] >= f["vendas_min"]
        and o["comissao"] >= f["comissao_min"]
        and f["preco_min"] <= o["preco"] <= f["preco_max"]
        and bool(o["titulo"])
    )


def pontuar(o: dict) -> float:
    """Comissão esperada por venda x força da promoção x prova social."""
    comissao_rs = o["preco"] * o["comissao"]
    forca = (o["desconto"] / 100) + 0.1
    prova = math.log10(o["vendas"] + 10) * (o["nota"] / 5)
    bonus = 1.0
    q = o.get("queda_real")
    if q is not None:
        bonus = 1.35 if q >= FILTROS["queda_real_min"] else 0.6   # desconto "de mentira" perde pontos
    return round(comissao_rs * forca * prova * bonus, 4)


def chave_titulo(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn")
    palavras = re.findall(r"[a-z0-9]+", t)
    return " ".join(palavras[:5])


def escolher(candidatas: list, total: int) -> list:
    """Remove repetidas, ordena por pontuação e respeita a cota de cada nicho."""
    vistos, unicas = set(), []
    for o in sorted(candidatas, key=lambda x: x["pontos"], reverse=True):
        k = chave_titulo(o["titulo"])
        if o["id"] in vistos or k in vistos:
            continue
        vistos.update({o["id"], k})
        unicas.append(o)

    cotas = {n: max(1, round(total * p)) for n, p in PESO_NICHO.items()}
    escolhidas, sobra = [], []
    uso = {n: 0 for n in PESO_NICHO}
    for o in unicas:
        if uso.get(o["nicho"], 0) < cotas.get(o["nicho"], 0):
            escolhidas.append(o)
            uso[o["nicho"]] = uso.get(o["nicho"], 0) + 1
        else:
            sobra.append(o)
    # completa com as melhores restantes se algum nicho não encheu a cota
    for o in sobra:
        if len(escolhidas) >= total:
            break
        escolhidas.append(o)
    return sorted(escolhidas[:total], key=lambda x: x["pontos"], reverse=True)
