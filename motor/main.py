"""Motor de ofertas Descontou — roda a cada hora (GitHub Actions) ou na mão.

Uso:
    python motor/main.py                       # rodada real (precisa das variáveis de ambiente)
    python motor/main.py --simulado arq.json   # usa respostas salvas da Shopee (teste)
    python motor/main.py --sem-telegram        # não posta no Telegram

Variáveis de ambiente:
    SHOPEE_APP_ID, SHOPEE_SECRET               (obrigatórias para a Shopee)
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID       (opcionais: sem elas, só atualiza o site)
"""
import argparse
import json
import os
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import config  # noqa: E402
from selecao import (agora, iso, ler_iso, registrar_preco, limpar_historico, queda_real,  # noqa: E402
                     passa_filtros, pontuar, escolher)
from shopee import ClienteShopee, ErroShopee, normalizar  # noqa: E402
from telegram import Telegram  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
ARQ_SITE = RAIZ / "site" / "ofertas.json"
ARQ_HIST = RAIZ / "dados" / "historico.json"
ARQ_POST = RAIZ / "dados" / "postados.json"
CAMPOS_SITE = ("id", "titulo", "nicho", "loja", "preco_antigo", "preco", "link", "imagem", "cupom", "adicionado", "verificado", "origem")


def ler(p: Path, padrao):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return padrao


def gravar(p: Path, dados) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)


def coletar(simulado: str | None) -> tuple[list, int, int]:
    """Busca todas as palavras de todos os nichos. Devolve (itens, buscas_ok, buscas_total)."""
    respostas = ler(Path(simulado), {}) if simulado else None
    cliente = None
    if respostas is None:
        cliente = ClienteShopee(os.environ.get("SHOPEE_APP_ID", ""), os.environ.get("SHOPEE_SECRET", ""))
    itens, ok, total = [], 0, 0
    for nicho, palavras in config.BUSCAS.items():
        for palavra in palavras:
            total += 1
            try:
                nos = respostas.get(palavra, []) if respostas is not None else cliente.buscar(palavra)
                ok += 1
            except Exception as e:  # uma busca com erro não derruba as outras
                print(f"[shopee] '{palavra}': {e}")
                continue
            for no in nos:
                o = normalizar(no, nicho)
                if o:
                    itens.append(o)
    return itens, ok, total


def rodar(args) -> int:
    t = agora()
    hoje = t.strftime("%Y-%m-%d")
    site_atual = ler(ARQ_SITE, {"ofertas": []})
    historico = ler(ARQ_HIST, {})
    postados = ler(ARQ_POST, {})
    anteriores = {o["id"]: o for o in site_atual.get("ofertas", [])}

    if not args.simulado and not (os.environ.get("SHOPEE_APP_ID") and os.environ.get("SHOPEE_SECRET")):
        print("[aviso] Shopee ainda não configurada (SHOPEE_APP_ID / SHOPEE_SECRET): site mantido como está.")
        return 0

    try:
        itens, ok, total = coletar(args.simulado)
    except ErroShopee as e:
        print(f"[erro] {e}")
        return 2
    if total and ok == 0:
        print("[erro] nenhuma busca funcionou: o site não foi alterado.")
        return 2

    # histórico + queda real + filtros + pontos
    candidatas = {}
    for o in itens:
        q = queda_real(historico, o["id"], o["preco"], hoje)
        registrar_preco(historico, o["id"], o["preco"], t)
        o["queda_real"] = q
        if q is not None and q <= 0 and o["desconto"] < 50:
            continue                       # preço não caiu de verdade: fora
        if not passa_filtros(o):
            continue
        o["pontos"] = pontuar(o)
        if o["id"] not in candidatas or o["pontos"] > candidatas[o["id"]]["pontos"]:
            candidatas[o["id"]] = o
    limpar_historico(historico, t)

    automaticas = escolher(list(candidatas.values()), config.MAX_OFERTAS_SITE)
    for o in automaticas:
        ant = anteriores.get(o["id"])
        o["adicionado"] = ant["adicionado"] if ant and ant.get("origem") == "auto" else iso(t)
        o["origem"], o["cupom"], o["verificado"] = "auto", "", iso(t)

    # ofertas manuais (painel) continuam por 7 dias; exemplos saem quando houver oferta real
    limite_manual = t - timedelta(days=7)
    manuais = [o for o in site_atual.get("ofertas", [])
               if o.get("origem") == "manual" and not o.get("exemplo")
               and ler_iso_seguro(o.get("adicionado")) >= limite_manual]
    exemplos = [o for o in site_atual.get("ofertas", []) if o.get("exemplo")]
    finais = manuais + [{k: o.get(k, "") for k in CAMPOS_SITE} for o in automaticas]
    if not finais:
        finais = exemplos
    gravar(ARQ_SITE, {"atualizado": iso(t), "ofertas": finais})
    gravar(ARQ_HIST, historico)

    # Telegram: só o que é novo (ou ficou 5%+ mais barato desde o último post)
    enviados = 0
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat and not args.sem_telegram:
        tg = Telegram(token, chat)
        fila = [o for o in manuais + automaticas if novo_para_postar(o, postados)]
        fila = intercalar_nichos(fila)[: config.MAX_POSTS_POR_RODADA]
        for o in fila:
            if tg.enviar(o):
                postados[o["id"]] = {"quando": iso(t), "preco": o["preco"]}
                enviados += 1
    limite_post = iso(t - timedelta(days=14))
    postados = {k: v for k, v in postados.items() if v.get("quando", "") >= limite_post}
    gravar(ARQ_POST, postados)

    print(f"[ok] buscas {ok}/{total} | itens {len(itens)} | aprovadas {len(candidatas)} | "
          f"no site {len(finais)} (auto {len(automaticas)}, manuais {len(manuais)}) | telegram {enviados}")
    return 0


def ler_iso_seguro(s):
    try:
        return ler_iso(s)
    except (TypeError, ValueError):
        return agora() - timedelta(days=365)


def novo_para_postar(o: dict, postados: dict) -> bool:
    p = postados.get(o["id"])
    return p is None or o["preco"] <= p.get("preco", 0) * 0.95


def intercalar_nichos(lista: list) -> list:
    """Alterna os nichos para o canal não ficar repetitivo."""
    por = {}
    for o in lista:
        por.setdefault(o["nicho"], []).append(o)
    saida = []
    while any(por.values()):
        for n in list(por):
            if por[n]:
                saida.append(por[n].pop(0))
    return saida


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--simulado")
    ap.add_argument("--sem-telegram", action="store_true")
    sys.exit(rodar(ap.parse_args()))
