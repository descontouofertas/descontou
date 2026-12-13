"""Historinhas em anime com os produtos do site (1 produto por vídeo, ~15-20 s, formato Reels/Shorts).

Personagens (mãe dona de casa, papai, jovem, vovó) em cenários (cozinha, sala, parque, banheiro, quarto)
vivem uma mini-história: problema → o produto aparece → usando o produto, com o preço → "link na bio".
O roteiro é escolhido pelo tipo de produto (palavras do título) e pelo nicho.

Desenho vetorial (cairo) + narração pt-BR (edge-tts) + foto real do produto.
Uso:
    python motor/historia.py --lote 3            # gera as próximas historinhas em historias/
    python motor/historia.py --id shopee-123 saida.mp4
"""
import argparse
import hashlib
import json
import math
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import cairocffi as cairo
import numpy as np
from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import vitrine as V  # noqa: E402
import institucional as I  # noqa: E402

W, H, FPS, SR = 1080, 1920, 30, I.SR
RAIZ = AQUI.parent
OFERTAS = RAIZ / "site" / "ofertas.json"
PASTA = RAIZ / "historias"
REGISTRO = RAIZ / "dados" / "historias.json"
DIAS_GUARDAR = 3

# =====================================================================
# ROTEIROS
# =====================================================================
# Cada roteiro: personagem, cenário, noite, e as 3 falas/legendas (problema, descoberta, uso) + título do fim.
# {nome} = nome curto do produto, {preco} = preço atual, {loja} = loja.
ROTEIROS = {
    "relogio": dict(
        quem="pai", onde="parque", pulso=True,
        problema=[("Seis da manhã. O papai saiu pra caminhar e esqueceu o celular em casa.", "6H DA MANHÃ.", "PAPAI SEM CELULAR"),
                  ("O papai prometeu caminhar todo dia, mas nunca sabe quanto andou.", "PROMESSA", "DE CAMINHAR"),
                  ("Domingo no parque, e o papai sem saber nem que horas são.", "DOMINGO.", "QUE HORAS SÃO?")],
        descoberta=[("Até que ele estreou o {nome}.", "NOVIDADE", "NO PULSO"),
                    ("Mas agora ele tem o {nome} no pulso.", "OLHA O", "PULSO DELE")],
        uso=[("Passos, horas e notificações, tudo no pulso. E custou só {preco}!", "TUDO", "NO PULSO"),
             ("Estiloso e conectado, por só {preco}!", "ESTILO", "E PRATICIDADE")],
        fim=("PAPAI", "CONECTADO.")),
    "fone": dict(
        quem="jovem", onde="sala",
        problema=[("O vizinho começou a obra bem na hora da série.", "DE NOVO?!", "OBRA DO VIZINHO"),
                  ("Ônibus lotado, barulho pra todo lado.", "SEGUNDA-FEIRA.", "BARULHO DEMAIS")],
        descoberta=[("Aí ela colocou o {nome}.", "A SOLUÇÃO", "CHEGOU"),
                    ("Mas ela tem um segredo: {nome}.", "O SEGREDO", "DELA")],
        uso=[("Só música e paz. E custou só {preco}!", "SÓ MÚSICA", "E PAZ"),
             ("Som perfeito, sem fio, por só {preco}!", "SEM FIO", "E SEM BARULHO")],
        fim=("PAZ NOS", "OUVIDOS.")),
    "som": dict(
        quem="pai", onde="parque",
        problema=[("Piquenique de domingo, e ninguém lembrou da música.", "DOMINGO.", "SEM MÚSICA?"),
                  ("Churrasco no fim de semana, e o celular tocando baixinho.", "CHURRASCO", "EM SILÊNCIO")],
        descoberta=[("O papai trouxe a {nome}.", "O PAPAI", "TROUXE"),
                    ("Mas o papai tinha uma carta na manga: {nome}.", "CARTA NA", "MANGA")],
        uso=[("Som alto o dia todo, e por só {preco}!", "SOM", "O DIA TODO"),
             ("Virou a festa da família, por só {preco}!", "FESTA", "GARANTIDA")],
        fim=("FESTA", "COM SOM.")),
    "bateria": dict(
        quem="jovem", onde="quarto",
        problema=[("Dez por cento de bateria, e ela nem saiu de casa.", "10%", "DE BATERIA"),
                  ("Celular descarregado bem na hora de pedir o carro.", "SOCORRO!", "SEM BATERIA")],
        descoberta=[("Mas na bolsa tem o {nome}.", "NA BOLSA", "DELA"),
                    ("Ainda bem que ela comprou o {nome}.", "AINDA", "BEM!")],
        uso=[("Carrega rapidinho, onde ela estiver. Por só {preco}!", "CARGA", "RAPIDINHO"),
             ("Bateria cheia o dia todo, por só {preco}!", "BATERIA", "CHEIA")],
        fim=("BATERIA", "NUNCA MAIS.")),
    "camera": dict(
        quem="pai", onde="sala",
        problema=[("O papai fica preocupado com a casa toda vez que viaja.", "VIAGEM", "PREOCUPADA"),
                  ("Quem será que deixou o portão aberto de novo?", "QUEM FOI?", "MISTÉRIO EM CASA")],
        descoberta=[("Até que ele instalou a {nome}.", "OLHO", "NA CASA"),
                    ("Aí ele resolveu: {nome}.", "RESOLVIDO", "")],
        uso=[("Agora ele vê tudo pelo celular, de qualquer lugar. Por só {preco}!", "TUDO", "PELO CELULAR"),
             ("Tranquilidade total, por só {preco}!", "CASA", "TRANQUILA")],
        fim=("CASA", "SEGURA.")),
    "tech": dict(
        quem="jovem", onde="sala",
        problema=[("Ela queria deixar o cantinho dela mais moderno.", "CANTINHO", "SEM GRAÇA"),
                  ("Home office de novo, e nada funcionando direito.", "HOME OFFICE", "SOFRIDO")],
        descoberta=[("Chegou o {nome}.", "CHEGOU!", ""),
                    ("Aí ela descobriu o {nome}.", "DESCOBERTA", "DO DIA")],
        uso=[("Ficou outro nível, e custou só {preco}!", "OUTRO", "NÍVEL"),
             ("Muito mais prático, por só {preco}!", "MAIS", "PRÁTICO")],
        fim=("CANTINHO", "TECH.")),
    "cozinha": dict(
        quem="mae", onde="cozinha",
        problema=[("Sete da noite. A família com fome, e a cozinha um caos.", "19H.", "TODO MUNDO COM FOME"),
                  ("Domingo, e a mãe sozinha na cozinha de novo.", "DOMINGO.", "COZINHA LOTADA"),
                  ("Pia cheia, comida no fogo e pouco tempo.", "CORRERIA", "NA COZINHA")],
        descoberta=[("Mas hoje ela tem uma aliada: {nome}.", "A ALIADA", "DA COZINHA"),
                    ("Até que chegou o {nome}.", "CHEGOU", "A AJUDA")],
        uso=[("Mais rápido, mais prático, e saiu por só {preco}!", "PRÁTICO", "E BARATO"),
             ("Cozinha organizada e família feliz, por só {preco}!", "FAMÍLIA", "FELIZ")],
        fim=("DONA DE CASA", "ESPERTA.")),
    "cama": dict(
        quem="vovo", onde="quarto", noite=True,
        problema=[("Onze da noite, e a vovó sem conseguir dormir.", "23H.", "CADÊ O SONO?"),
                  ("Cama velha, noite mal dormida, de novo.", "NOITE", "MAL DORMIDA")],
        descoberta=[("Até que chegou {nome}.", "CHEGOU", "O CONFORTO"),
                    ("A neta deu de presente: {nome}.", "PRESENTE", "DA NETA")],
        uso=[("Macio, cheiroso, e por só {preco}. Boa noite!", "MACIO", "E CHEIROSO"),
             ("Agora é sono dos sonhos, por só {preco}!", "SONO", "DOS SONHOS")],
        fim=("SONINHO", "DOS SONHOS.")),
    "banheiro": dict(
        quem="mae", onde="banheiro",
        problema=[("Banheiro bagunçado, coisa pra todo lado.", "BAGUNÇA", "NO BANHEIRO"),
                  ("Visita chegando, e o banheiro daquele jeito.", "VISITA", "CHEGANDO!")],
        descoberta=[("Mas ela achou {nome}.", "ACHADINHO", "DO DIA"),
                    ("A solução: {nome}.", "A SOLUÇÃO", "")],
        uso=[("Tudo no lugar, e por só {preco}!", "TUDO", "NO LUGAR"),
             ("Banheiro de revista, por só {preco}!", "BANHEIRO", "DE REVISTA")],
        fim=("CASA", "ARRUMADA.")),
    "barba": dict(
        quem="pai", onde="banheiro",
        problema=[("Segunda de manhã, reunião às oito, e a barba por fazer.", "7H50.", "REUNIÃO ÀS 8"),
                  ("Casamento hoje, e o papai todo desarrumado.", "CASAMENTO", "HOJE!")],
        descoberta=[("Ainda bem que ele tem o {nome}.", "AINDA", "BEM!"),
                    ("Hora do {nome}.", "HORA", "DO TRATO")],
        uso=[("Pronto em dois minutos, e custou só {preco}!", "PRONTO EM", "2 MINUTOS"),
             ("Na régua, por só {preco}!", "NA", "RÉGUA")],
        fim=("PAPAI", "NA RÉGUA.")),
    "cabelo": dict(
        quem="jovem", onde="banheiro",
        problema=[("Festa às nove, e o cabelo ainda armado.", "FESTA ÀS 9.", "CABELO ARMADO"),
                  ("Acordou atrasada, e o cabelo não colabora.", "ATRASADA", "E DESCABELADA")],
        descoberta=[("Mas ela tem o {nome}.", "O SEGREDO", "DELA"),
                    ("Hora do {nome}.", "HORA", "DA MÁGICA")],
        uso=[("Cabelo lindo em minutos, e só {preco}!", "CABELO", "DE SALÃO"),
             ("Resultado de salão, por só {preco}!", "RESULTADO", "DE SALÃO")],
        fim=("CABELO", "DE SALÃO.")),
    "fitness": dict(
        quem="pai", onde="parque",
        problema=[("O papai prometeu voltar a treinar, mas cansa rapidinho.", "CANSADO", "JÁ?"),
                  ("Segunda-feira: dia de começar o treino. De novo.", "SEGUNDA.", "DIA DE TREINO")],
        descoberta=[("Aí ele reforçou com {nome}.", "REFORÇO", "NO TREINO"),
                    ("O segredo dele agora: {nome}.", "O SEGREDO", "DELE")],
        uso=[("Mais disposição, e por só {preco}!", "MAIS", "DISPOSIÇÃO"),
             ("Treino em dia, por só {preco}!", "TREINO", "EM DIA")],
        fim=("PAPAI", "FITNESS.")),
    "beleza": dict(
        quem="jovem", onde="quarto",
        problema=[("Encontro no sábado, e ela querendo se sentir linda.", "SÁBADO.", "ENCONTRO!"),
                  ("Ela queria um momento só dela, depois de uma semana puxada.", "SEMANA", "PUXADA")],
        descoberta=[("O segredo? {nome}.", "O SEGREDO", "DELA"),
                    ("Aí ela se deu de presente: {nome}.", "PRESENTE", "PRA ELA")],
        uso=[("Resultado de diva, gastando só {preco}!", "RESULTADO", "DE DIVA"),
             ("Autoestima lá em cima, por só {preco}!", "AUTOESTIMA", "EM ALTA")],
        fim=("AUTOESTIMA", "EM ALTA.")),
    "moda_m": dict(
        quem="pai", onde="quarto",
        problema=[("Churrasco da firma amanhã, e o papai sem roupa pra ir.", "AMANHÃ.", "SEM ROUPA PRA IR"),
                  ("Guarda-roupa do papai: tudo velho e desbotado.", "GUARDA-ROUPA", "DESBOTADO")],
        descoberta=[("Aí ele achou {nome}.", "ACHADINHO", "DO PAPAI"),
                    ("A esposa deu a dica: {nome}.", "DICA", "DA ESPOSA")],
        uso=[("Ficou estiloso, e pagou só {preco}!", "FICOU", "ESTILOSO"),
             ("Confortável e bonito, por só {preco}!", "APROVADO", "")],
        fim=("PAPAI", "ESTILOSO.")),
    "tenis": dict(
        quem="pai", onde="parque",
        problema=[("Corrida no parque, e o tênis velho apertando.", "PÉ", "DOLORIDO"),
                  ("O papai quer correr, mas o tênis já era.", "TÊNIS", "ACABADO")],
        descoberta=[("Até que ele estreou o {nome}.", "ESTREIA", "NO PARQUE"),
                    ("Chegou o {nome}.", "CHEGOU!", "")],
        uso=[("Leve, confortável, e por só {preco}!", "LEVE", "E CONFORTÁVEL"),
             ("Pronto pra correr, por só {preco}!", "PRONTO", "PRA CORRER")],
        fim=("PAPAI", "CORREDOR.")),
    "moda_f": dict(
        quem="jovem", onde="quarto",
        problema=[("Sábado tem passeio, e ela com aquela sensação de nada pra vestir.", "NADA", "PRA VESTIR"),
                  ("Aniversário da amiga hoje, e nenhum look novo.", "ANIVERSÁRIO", "HOJE!")],
        descoberta=[("Até que achou {nome}.", "ACHADINHO", "DO DIA"),
                    ("Ainda bem que chegou {nome}.", "CHEGOU", "A TEMPO")],
        uso=[("Linda, confortável, e por só {preco}!", "LOOK", "APROVADO"),
             ("Arrasou, gastando só {preco}!", "ARRASOU", "")],
        fim=("LOOK", "APROVADO.")),
    "casa": dict(
        quem="mae", onde="sala",
        problema=[("Casa cheia no fim de semana, e tudo por fazer.", "FIM DE SEMANA", "CASA CHEIA"),
                  ("A mãe queria dar um jeito na casa sem gastar muito.", "CASA", "SEM GRAÇA")],
        descoberta=[("Até que ela achou {nome}.", "ACHADINHO", "DA MAMÃE"),
                    ("A solução: {nome}.", "A SOLUÇÃO", "")],
        uso=[("Facilitou a vida, e por só {preco}!", "VIDA", "MAIS FÁCIL"),
             ("Casa linda, por só {preco}!", "CASA", "LINDA")],
        fim=("DONA DE CASA", "ESPERTA.")),
}

# (roteiro, palavras do título) — a primeira que bater vale
REGRAS = [
    ("relogio", ["smartwatch", "relógio", "relogio", "smart band", "band 1", "pulseira inteligente"]),
    ("fone", ["fone", "headset", "earbud", "headphone"]),
    ("som", ["caixa de som", "speaker", "soundbar"]),
    ("bateria", ["power bank", "powerbank", "carregador", "bateria portátil"]),
    ("camera", ["câmera", "camera"]),
    ("barba", ["barbeador", "aparador", "máquina de cortar", "barba", "oneblade"]),
    ("cabelo", ["prancha", "escova secadora", "secador", "alisadora", "modeladora", "capilar", "máscara",
                "escova massageadora", "shampoo", "cachos"]),
    ("fitness", ["creatina", "whey", "pré-treino"]),
    ("tenis", ["tênis", "tenis"]),
    ("cama", ["lençol", "lencol", "colcha", "travesseiro", "jogo de cama", "edredom", "pijama", "cobertor"]),
    ("banheiro", ["tapete de banheiro", "prateleira", "banheiro", "toalha", "porta shampoo"]),
    ("cozinha", ["air fryer", "airfryer", "panela", "frigideira", "pote", "cortador", "processador", "triturador",
                 "cafeteira", "garrafa", "copo", "escorredor", "tempero", "jantar", "grill", "sanduicheira",
                 "térmica", "louça", "cozinha", "liquidificador", "faca", "talher", "chaleira"]),
    ("moda_m", ["masculin", "polo", "cueca", "bermuda", "meias", "boné"]),
]
PADRAO_NICHO = {"casa": "casa", "tech": "tech", "beleza": "beleza", "moda": "moda_f"}

PERSONAGENS = {
    "mae": dict(pele="#FFE0CC", pele_s="#F2BFA8", cabelo="#4A2B2B", cabelo_s="#6B3D3A", estilo="coque",
                roupa="#F7A8C0", roupa_s="#E68AA0", avental=True, olho="#8A4B2F", barba=False, oculos=False),
    "pai": dict(pele="#F1C7A5", pele_s="#D9A882", cabelo="#2B1D1A", cabelo_s="#4A332C", estilo="curto",
                roupa="#5B8DEF", roupa_s="#3F6FD0", avental=False, olho="#3B2A20", barba=True, oculos=False),
    "jovem": dict(pele="#FFE6D6", pele_s="#F4C4AE", cabelo="#7A3E2E", cabelo_s="#A05A40", estilo="rabo",
                  roupa="#FFD166", roupa_s="#F0B53D", avental=False, olho="#5A3A8A", barba=False, oculos=False),
    "vovo": dict(pele="#FADBC8", pele_s="#E8B9A0", cabelo="#C9C5CF", cabelo_s="#E6E2EC", estilo="coque",
                 roupa="#9AD0C2", roupa_s="#73B5A5", avental=False, olho="#4B3A55", barba=False, oculos=True),
}
NOMES_QUEM = {"mae": "Mamãe", "pai": "Papai", "jovem": "Achadinho", "vovo": "Vovó"}
EMOJI = {"relogio": "⌚", "fone": "🎧", "som": "🔊", "bateria": "🔋", "camera": "📷", "tech": "✨", "cozinha": "🍳",
         "cama": "😴", "banheiro": "🛁", "barba": "🪒", "cabelo": "💇‍♀️", "fitness": "💪", "beleza": "💄",
         "moda_m": "👔", "tenis": "👟", "moda_f": "👗", "casa": "🏠"}


def _sem_acento(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def tipo_roteiro(o):
    t = " " + o.get("titulo", "").lower() + " "
    ta = _sem_acento(t)
    for nome, chaves in REGRAS:
        for k in chaves:
            if k in t or _sem_acento(k) in ta:
                return nome
    return PADRAO_NICHO.get(o.get("nicho"), "casa")


def nome_curto(titulo):
    t = re.split(r"\s+(?:com|para|de \d|-|–|\|)\s+", titulo, maxsplit=1)[0]
    p = t.split()
    if len(p) > 6:
        t = " ".join(p[:6])
    return t.strip(" ,.")


def montar_roteiro(o):
    tipo = tipo_roteiro(o)
    R = ROTEIROS[tipo]
    rnd = random.Random(int(hashlib.md5((o["id"] + _hoje_brt()).encode()).hexdigest(), 16))
    nome = nome_curto(o["titulo"])
    preco = V._brl(float(o["preco"]))
    fmt = lambda s: s.format(nome=nome, preco=preco, loja=o.get("loja", ""))
    cenas = []
    for chave in ("problema", "descoberta", "uso"):
        fala, l1, l2 = rnd.choice(R[chave])
        cenas.append(dict(cena=chave, fala=fmt(fala), l1=l1, l2=l2))
    cenas.append(dict(cena="cta", fala="Esse achadinho tá no Descontou! Curte o vídeo e segue a página pra não perder nenhuma oferta. Link na bio!", l1="", l2=""))
    return dict(tipo=tipo, quem=R["quem"], onde=R["onde"], noite=R.get("noite", False), pulso=R.get("pulso", False),
                fim=R["fim"], nome=nome, cenas=cenas, seed=rnd.randint(0, 10 ** 6))


def _hoje_brt():
    return (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%Y-%m-%d")


# =====================================================================
# DESENHO
# =====================================================================
CONTORNO = "#3B2430"


def rgb(h, a=1.0):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = min(max(x, 0.0), 1.0)
    return 3 * x * x - 2 * x * x * x


def contorno(c, w=5):
    c.set_source_rgba(*rgb(CONTORNO))
    c.set_line_width(w)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.stroke()


def preencher(c, cor, linha=5):
    c.set_source_rgba(*(rgb(cor) if isinstance(cor, str) else cor))
    c.fill_preserve()
    contorno(c, linha)


def elipse(c, x, y, rx, ry):
    c.save(); c.translate(x, y); c.scale(rx, ry); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore()


def rret(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def grad_v(c, x, y, w, h, c1, c2):
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgba(0, *rgb(c1)); g.add_color_stop_rgba(1, *rgb(c2))
    c.rectangle(x, y, w, h); c.set_source(g); c.fill()


def janela(c, t, x, y, w, h, noite, rnd_estrelas):
    rret(c, x, y, w, h, 20)
    if noite:
        g = cairo.LinearGradient(0, y, 0, y + h); g.add_color_stop_rgba(0, *rgb("#0E1240")); g.add_color_stop_rgba(1, *rgb("#3A2E6E"))
    else:
        g = cairo.LinearGradient(0, y, 0, y + h); g.add_color_stop_rgba(0, *rgb("#7EC8F8")); g.add_color_stop_rgba(1, *rgb("#D6F0FF"))
    c.set_source(g); c.fill_preserve(); contorno(c, 9)
    c.save(); rret(c, x, y, w, h, 20); c.clip()
    if noite:
        for sx, sy, sr, ph in rnd_estrelas:
            a = 0.5 + 0.5 * math.sin(t * 2.2 + ph)
            c.arc(x + sx * w, y + sy * h * 0.6, sr, 0, 2 * math.pi); c.set_source_rgba(1, 1, 0.9, 0.35 + 0.6 * a); c.fill()
        c.arc(x + w * 0.72, y + h * 0.25, 38, 0, 2 * math.pi); c.set_source_rgba(*rgb("#FFF4C9")); c.fill()
        c.arc(x + w * 0.72 + 16, y + h * 0.25 - 10, 33, 0, 2 * math.pi); c.set_source_rgba(*rgb("#1A1A4E")); c.fill()
    else:
        c.arc(x + w * 0.75, y + h * 0.25, 42, 0, 2 * math.pi); c.set_source_rgba(*rgb("#FFE066")); c.fill()
        for i in range(3):
            cx = x + ((t * 18 + i * w * 0.45) % (w + 160)) - 80
            cy = y + h * (0.35 + 0.18 * i)
            for dx, r in ((0, 26), (28, 34), (60, 24)):
                c.arc(cx + dx, cy, r, 0, 2 * math.pi)
            c.set_source_rgba(1, 1, 1, 0.95); c.fill()
    c.restore()
    c.move_to(x + w / 2, y); c.line_to(x + w / 2, y + h); c.move_to(x, y + h / 2); c.line_to(x + w, y + h / 2); contorno(c, 7)


def planta(c, t, x0, y0, s=1.0):
    for i in range(7):
        a = -1.0 + i * 0.33 + 0.05 * math.sin(t * 1.4 + i)
        c.move_to(x0, y0)
        c.curve_to(x0 + 40 * s * math.sin(a), y0 - 80 * s, x0 + 90 * s * math.sin(a), y0 - 160 * s,
                   x0 + 100 * s * math.sin(a), y0 - (230 + i * 6) * s)
        c.set_source_rgba(*rgb("#4E9A6B")); c.set_line_width(8 * s); c.stroke()
        elipse(c, x0 + 100 * s * math.sin(a), y0 - (236 + i * 6) * s, 26 * s, 14 * s); preencher(c, "#7BC48F", 3)
    rret(c, x0 - 60 * s, y0 - 10 * s, 120 * s, 130 * s, 22 * s); preencher(c, "#E7C6A5", 5)


class Cenario:
    def __init__(self, onde, noite, seed):
        self.onde, self.noite = onde, noite
        r = random.Random(seed)
        self.estrelas = [(r.random(), r.random(), r.uniform(1.5, 3.5), r.uniform(0, 6)) for _ in range(20)]
        self.arvores = [(r.uniform(-300, 1380), r.uniform(560, 700), r.uniform(70, 140), r.choice(["#6CC68A", "#4FAE70", "#88D49B"])) for _ in range(11)]
        self.flores = [(r.uniform(-300, 1380), r.uniform(1300, 1900), r.choice(["#FF8FA3", "#FFD166", "#FFFFFF"])) for _ in range(40)]

    def fundo(self, c, t):
        getattr(self, "f_" + self.onde)(c, t)

    def frente(self, c, t):
        f = getattr(self, "fr_" + self.onde, None)
        if f:
            f(c, t)

    # ---- cozinha ----
    def f_cozinha(self, c, t):
        grad_v(c, -700, -700, W + 1400, 2600, "#FFF3DF", "#FFE2BF")
        # armários de cima
        for i, x in enumerate(range(-300, 1400, 260)):
            rret(c, x, 230, 240, 440, 16); preencher(c, "#9AD0C2", 6)
            rret(c, x + 20, 250, 200, 400, 10); preencher(c, "#B7E1D6", 4)
            rret(c, x + 105, 590, 30, 12, 6); preencher(c, "#F6C453", 3)
        # azulejos
        c.rectangle(-700, 720, W + 1400, 560); c.set_source_rgba(*rgb("#FFFFFF")); c.fill()
        c.set_source_rgba(*rgb("#E8D9C4")); c.set_line_width(3)
        for yy in range(720, 1280, 70):
            c.move_to(-700, yy); c.line_to(W + 700, yy)
        for xx in range(-700, W + 700, 70):
            c.move_to(xx, 720); c.line_to(xx, 1280)
        c.stroke()
        janela(c, t, 650, 760, 330, 300, self.noite, self.estrelas)
        planta(c, t, 160, 1180, 0.6)
        # panelas penduradas
        c.move_to(60, 760); c.line_to(560, 760); contorno(c, 6)
        for i, (px, r) in enumerate([(160, 48), (300, 60), (450, 42)]):
            sw = 0.04 * math.sin(t * 1.5 + i)
            c.save(); c.translate(px, 760); c.rotate(sw)
            c.move_to(0, 0); c.line_to(0, 40); contorno(c, 5)
            c.arc(0, 40 + r, r, 0, 2 * math.pi); preencher(c, "#F28C6B", 5)
            c.restore()

    def fr_cozinha(self, c, t):
        rret(c, -700, 1500, W + 1400, 60, 14); preencher(c, "#C98B5C", 7)
        c.rectangle(-700, 1560, W + 1400, 1000); c.set_source_rgba(*rgb("#F6E7D3")); c.fill_preserve(); contorno(c, 7)
        for x in range(-260, 1400, 300):
            rret(c, x, 1600, 260, 380, 14); preencher(c, "#FFF8EE", 5)
            rret(c, x + 100, 1630, 60, 14, 7); preencher(c, "#F6C453", 3)
        # tábua e vapor de uma panela
        rret(c, 70, 1440, 280, 70, 20); preencher(c, "#E0A96D", 5)
        for i in range(3):
            k = (t * 0.3 + i / 3) % 1
            c.move_to(900 + i * 40, 1430 - k * 300)
            c.curve_to(880 + i * 40, 1380 - k * 300, 930 + i * 40, 1350 - k * 300, 900 + i * 40, 1300 - k * 300)
            c.set_source_rgba(1, 1, 1, 0.5 * math.sin(math.pi * k)); c.set_line_width(18); c.stroke()
        rret(c, 800, 1380, 220, 130, 30); preencher(c, "#5B6B7C", 6)
        rret(c, 790, 1370, 240, 26, 12); preencher(c, "#7A8A9B", 5)

    # ---- sala ----
    def f_sala(self, c, t):
        grad_v(c, -700, -700, W + 1400, 2300, "#FCE3E9" if not self.noite else "#5A4E8C", "#F8CFD9" if not self.noite else "#3E3570")
        c.rectangle(-700, 1600, W + 1400, 1000); c.set_source_rgba(*rgb("#C98B5C")); c.fill()
        janela(c, t, 640, 330, 360, 420, self.noite, self.estrelas)
        for x in (600, 1000):  # cortinas
            c.move_to(x, 300); c.curve_to(x + 40, 500, x - 30, 700, x + 20, 800); c.line_to(x + 70, 800)
            c.curve_to(x + 30, 600, x + 90, 450, x + 70, 300); c.close_path(); preencher(c, "#FFB4A2", 5)
        rret(c, 80, 380, 300, 230, 10); preencher(c, "#FFFFFF", 7)   # quadro
        c.move_to(110, 580); c.line_to(200, 460); c.line_to(260, 540); c.line_to(300, 490); c.line_to(350, 580)
        c.close_path(); preencher(c, "#9AD0C2", 4)
        c.arc(310, 440, 22, 0, 2 * math.pi); preencher(c, "#FFD166", 3)
        # abajur com luz
        rg = cairo.RadialGradient(120, 900, 10, 120, 900, 420)
        rg.add_color_stop_rgba(0, 1, 0.86, 0.5, 0.35); rg.add_color_stop_rgba(1, 1, 0.86, 0.5, 0)
        c.rectangle(-700, 0, W + 1400, H); c.set_source(rg); c.fill()
        c.move_to(120, 950); c.line_to(120, 1600); contorno(c, 9)
        c.move_to(40, 950); c.line_to(200, 950); c.line_to(160, 820); c.line_to(80, 820); c.close_path(); preencher(c, "#FFE8A3", 6)
        planta(c, t, 990, 1560, 0.9)
        # sofá atrás
        rret(c, -120, 1230, 1320, 300, 60); preencher(c, "#7E6BC4", 7)
        for x in (-60, 300, 660):
            rret(c, x, 1260, 340, 240, 40); preencher(c, "#9585D6", 5)

    # ---- quarto ----
    def f_quarto(self, c, t):
        grad_v(c, -700, -700, W + 1400, 2300, "#2F3A6B" if self.noite else "#DCEBFF", "#45508A" if self.noite else "#C5DBFA")
        c.rectangle(-700, 1620, W + 1400, 1000); c.set_source_rgba(*rgb("#8C6A9E" if self.noite else "#E8C9A8")); c.fill()
        janela(c, t, 80, 330, 340, 400, self.noite, self.estrelas)
        # espelho
        elipse(c, 860, 620, 150, 230); preencher(c, "#F6C453", 9)
        elipse(c, 860, 620, 125, 205); c.set_source_rgba(*rgb("#E6F4FF")); c.fill_preserve(); contorno(c, 5)
        c.move_to(790, 520); c.line_to(840, 460); c.move_to(800, 580); c.line_to(880, 480)
        c.set_source_rgba(1, 1, 1, 0.9); c.set_line_width(10); c.stroke()
        # cabeceira da cama + travesseiros
        rret(c, -150, 1150, 1380, 420, 80); preencher(c, "#B5838D" if self.noite else "#FFB4A2", 7)
        for x in (60, 640):
            rret(c, x, 1330, 380, 170, 70); preencher(c, "#FFFFFF", 6)
        if self.noite:
            rg = cairo.RadialGradient(980, 1150, 10, 980, 1150, 360)
            rg.add_color_stop_rgba(0, 1, 0.85, 0.5, 0.45); rg.add_color_stop_rgba(1, 1, 0.85, 0.5, 0)
            c.rectangle(-700, 0, W + 1400, H); c.set_source(rg); c.fill()
            c.move_to(930, 1130); c.line_to(1030, 1130); c.line_to(1010, 1040); c.line_to(950, 1040); c.close_path(); preencher(c, "#FFE8A3", 5)
            for i in range(3):  # zzz
                k = (t * 0.35 + i / 3) % 1
                c.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                c.set_font_size(40 + 30 * k); c.move_to(720 + 60 * k + i * 20, 820 - 260 * k)
                c.set_source_rgba(1, 1, 1, 0.7 * (1 - k)); c.show_text("z")

    # ---- banheiro ----
    def f_banheiro(self, c, t):
        grad_v(c, -700, -700, W + 1400, 2300, "#D7F2EE", "#BFE7E1")
        c.set_source_rgba(*rgb("#A9DCD4", 0.8)); c.set_line_width(3)
        for i, yy in enumerate(range(-470, 1560, 110)):
            c.move_to(-700, yy); c.line_to(W + 700, yy)
            for xx in range(-715 if i % 2 else -660, W + 700, 110):
                c.move_to(xx, yy); c.line_to(xx, yy + 110)
        c.stroke()
        rret(c, 330, 260, 460, 520, 40); preencher(c, "#F6C453", 9)   # espelho
        rret(c, 355, 285, 410, 470, 30); c.set_source_rgba(*rgb("#EAF8FF")); c.fill_preserve(); contorno(c, 5)
        c.move_to(420, 380); c.line_to(500, 300); c.move_to(430, 460); c.line_to(560, 330)
        c.set_source_rgba(1, 1, 1, 0.9); c.set_line_width(12); c.stroke()
        for yy in (620, 820):
            rret(c, 840, yy, 260, 20, 8); preencher(c, "#FFFFFF", 4)
        for fx, fy, fw, fh, cor in [(860, 620, 46, 100, "#FFC8DD"), (920, 620, 40, 70, "#BDE0FE"), (975, 620, 54, 120, "#CDB4DB"),
                                    (860, 820, 60, 80, "#B8E0D2"), (940, 820, 44, 110, "#FFD6A5")]:
            rret(c, fx, fy - fh, fw, fh, 12); preencher(c, cor, 4)
        planta(c, t, 110, 1460, 0.8)
        for i in range(6):   # bolhas
            k = (t * 0.15 + i / 6) % 1
            c.arc(120 + i * 170, 1500 - k * 1100, 10 + (i % 3) * 5, 0, 2 * math.pi)
            c.set_source_rgba(1, 1, 1, 0.7 * (1 - k)); c.set_line_width(3); c.stroke()

    def fr_banheiro(self, c, t):
        rret(c, -700, 1520, W + 1400, 50, 14); preencher(c, "#FFFFFF", 7)
        c.rectangle(-700, 1570, W + 1400, 1000); c.set_source_rgba(*rgb("#E5F3F1")); c.fill_preserve(); contorno(c, 7)
        elipse(c, 540, 1545, 200, 30); preencher(c, "#DCEFF5", 5)
        c.move_to(540, 1515); c.line_to(540, 1450); c.line_to(600, 1450); contorno(c, 12)

    # ---- parque ----
    def f_parque(self, c, t):
        grad_v(c, -700, -700, W + 1400, 1500, "#6EC3FF", "#CDEFFF")
        c.save(); c.translate(870, 300); c.rotate(t * 0.3)
        for i in range(12):
            c.move_to(0, 0); c.line_to(230 * math.cos(i * math.pi / 6 - 0.08), 230 * math.sin(i * math.pi / 6 - 0.08))
            c.line_to(230 * math.cos(i * math.pi / 6 + 0.08), 230 * math.sin(i * math.pi / 6 + 0.08)); c.close_path()
            c.set_source_rgba(1, 0.95, 0.6, 0.35); c.fill()
        c.restore()
        c.arc(870, 300, 85, 0, 2 * math.pi); preencher(c, "#FFE066", 6)
        for i in range(3):
            cx = ((t * 25 + i * 520) % 1700) - 400
            cy = 220 + i * 140
            for dx, r in ((0, 40), (45, 55), (100, 38)):
                c.arc(cx + dx, cy, r, 0, 2 * math.pi)
            c.set_source_rgba(1, 1, 1, 0.95); c.fill()
        c.move_to(-700, 820); c.curve_to(0, 620, 500, 760, 1000, 640); c.curve_to(1300, 580, 1600, 700, 1800, 700)
        c.line_to(1800, 2600); c.line_to(-700, 2600); c.close_path(); c.set_source_rgba(*rgb("#9ED99A")); c.fill()
        for x, y, r, cor in self.arvores:
            c.rectangle(x - 10, y, 20, r * 1.1); c.set_source_rgba(*rgb("#8B5E3C")); c.fill()
            for dx, dy, k in ((0, -r * 0.3, 1), (-r * 0.6, 0, 0.8), (r * 0.6, 0, 0.8)):
                c.arc(x + dx, y + dy, r * 0.62 * k, 0, 2 * math.pi)
            c.set_source_rgba(*rgb(cor)); c.fill()
        c.rectangle(-700, 1000, W + 1400, 1600); c.set_source_rgba(*rgb("#7CCB7A")); c.fill()
        # caminho
        c.move_to(380, 1000); c.line_to(700, 1000); c.line_to(1300, 2600); c.line_to(-200, 2600); c.close_path()
        c.set_source_rgba(*rgb("#F2D7A6")); c.fill()
        for x, y, cor in self.flores:
            c.arc(x, y, 9, 0, 2 * math.pi); c.set_source_rgba(*rgb(cor)); c.fill()


def personagem(c, t, p, e):
    """Busto estilo anime. e: expr (triste|surpresa|feliz|neutro), braco (0..1), pulso (0..1), anda (bool)."""
    c.save()
    bob = 6 * math.sin(t * (6 if e.get("anda") else 1.2))
    c.translate(0, bob)
    c.translate(560, 1000); c.rotate(0.025 * math.sin(t * 0.9)); c.translate(-560, -1000)
    # cabelo de trás
    if p["estilo"] in ("coque",):
        elipse(c, 560, 920, 118, 125); preencher(c, p["cabelo"], 5)
        elipse(c, 560, 772, 62, 52); preencher(c, p["cabelo"], 5)
        c.move_to(530, 760); c.curve_to(550, 740, 580, 745, 595, 765); contorno(c, 3)
    elif p["estilo"] == "rabo":
        sw = 18 * math.sin(t * 2.2)
        c.move_to(620, 820); c.curve_to(760 + sw, 820, 760 + sw, 1050, 700 + sw, 1180)
        c.curve_to(690, 1060, 660, 940, 600, 880); c.close_path(); preencher(c, p["cabelo"], 5)
        elipse(c, 560, 930, 108, 120); preencher(c, p["cabelo"], 5)
    # tronco
    c.move_to(330, 1920); c.line_to(345, 1300); c.curve_to(350, 1190, 420, 1150, 505, 1118); c.line_to(615, 1118)
    c.curve_to(700, 1150, 770, 1190, 775, 1300); c.line_to(790, 1920); c.close_path(); preencher(c, p["roupa"], 6)
    c.move_to(470, 1300); c.curve_to(480, 1500, 470, 1700, 460, 1920); c.set_source_rgba(*rgb(p["roupa_s"], 0.6)); c.set_line_width(10); c.stroke()
    # pescoço + gola
    c.rectangle(528, 1040, 64, 90); c.set_source_rgba(*rgb(p["pele"])); c.fill()
    c.move_to(528, 1040); c.line_to(528, 1118); c.move_to(592, 1040); c.line_to(592, 1118); contorno(c, 5)
    c.move_to(510, 1118); c.line_to(560, 1185); c.line_to(610, 1118); c.close_path(); preencher(c, p["pele"], 5)
    c.move_to(528, 1070); c.curve_to(545, 1085, 575, 1085, 592, 1070); c.set_source_rgba(*rgb(p["pele_s"])); c.set_line_width(6); c.stroke()
    if p["avental"]:
        c.move_to(440, 1290); c.line_to(510, 1130); c.move_to(680, 1290); c.line_to(610, 1130); contorno(c, 8)
        rret(c, 420, 1280, 280, 700, 40); preencher(c, "#FFFFFF", 6)
        c.move_to(430, 1330); c.line_to(690, 1330); c.set_source_rgba(*rgb("#F7A8C0")); c.set_line_width(14); c.stroke()
        rret(c, 480, 1560, 160, 110, 18); preencher(c, "#FFE3EC", 4)
    # rosto
    c.move_to(470, 930); c.curve_to(468, 1010, 510, 1062, 560, 1066); c.curve_to(610, 1062, 652, 1010, 650, 930)
    c.curve_to(650, 860, 610, 830, 560, 830); c.curve_to(510, 830, 470, 860, 470, 930); c.close_path()
    preencher(c, p["pele"], 5)
    if p["barba"]:
        c.move_to(478, 990); c.curve_to(500, 1050, 530, 1066, 560, 1066); c.curve_to(590, 1066, 620, 1050, 642, 990)
        c.curve_to(620, 1030, 600, 1040, 560, 1040); c.curve_to(520, 1040, 500, 1030, 478, 990); c.close_path()
        c.set_source_rgba(*rgb("#3B2A20", 0.38)); c.fill()
    # cabelo da frente
    if p["estilo"] == "curto":
        c.move_to(462, 940); c.curve_to(450, 820, 500, 770, 560, 768)
        for i, x in enumerate((580, 610, 640)):
            c.line_to(x, 770 - 22 * (i % 2))
        c.curve_to(670, 810, 668, 880, 658, 940); c.curve_to(650, 880, 620, 870, 600, 860)
        c.curve_to(570, 880, 530, 870, 510, 880); c.curve_to(490, 870, 470, 900, 462, 940); c.close_path()
        preencher(c, p["cabelo"], 5)
        c.move_to(520, 800); c.curve_to(560, 790, 600, 795, 630, 815); c.set_source_rgba(*rgb(p["cabelo_s"])); c.set_line_width(8); c.stroke()
    else:
        c.move_to(458, 1010); c.curve_to(440, 900, 470, 790, 560, 785); c.curve_to(650, 790, 680, 900, 662, 1010)
        c.curve_to(650, 950, 640, 920, 635, 900); c.curve_to(610, 880, 590, 905, 575, 880)
        c.curve_to(555, 905, 525, 880, 505, 900); c.curve_to(490, 920, 475, 950, 458, 1010); c.close_path()
        preencher(c, p["cabelo"], 5)
        c.move_to(500, 815); c.curve_to(540, 800, 590, 800, 625, 820); c.set_source_rgba(*rgb(p["cabelo_s"])); c.set_line_width(9); c.stroke()
        if p["estilo"] == "rabo":
            elipse(c, 640, 835, 18, 14); preencher(c, "#FF6B8B", 4)
    expr = e.get("expr", "neutro")
    pisca = (t % 3.7) < 0.12
    # blush
    for bx in (505, 615):
        elipse(c, bx, 995, 26, 12); c.set_source_rgba(*rgb("#FF8FA3", 0.65 if expr == "feliz" else 0.4)); c.fill()
    # olhos
    esc = 1.15 if expr == "surpresa" else 1.0
    for ex, lado in ((520, -1), (600, 1)):
        if expr == "feliz" or pisca:
            if expr == "feliz":
                c.move_to(ex - 24, 958); c.curve_to(ex - 10, 936, ex + 10, 936, ex + 24, 958)
            else:
                c.move_to(ex - 24, 952); c.curve_to(ex - 10, 964, ex + 10, 964, ex + 24, 952)
            contorno(c, 6)
        else:
            elipse(c, ex, 950, 24 * esc, 30 * esc); c.set_source_rgba(1, 1, 1, 1); c.fill()
            elipse(c, ex, 954, 18 * esc, 26 * esc)
            gi = cairo.LinearGradient(0, 928, 0, 980)
            gi.add_color_stop_rgba(0, *rgb("#1F1420")); gi.add_color_stop_rgba(1, *rgb(p["olho"]))
            c.set_source(gi); c.fill()
            elipse(c, ex, 956, 9 * esc, 13 * esc); c.set_source_rgba(*rgb("#1B0E1C")); c.fill()
            elipse(c, ex - 7, 942, 7, 9); c.set_source_rgba(1, 1, 1, 1); c.fill()
            c.arc(ex + 8, 966, 3.5, 0, 2 * math.pi); c.fill()
            c.move_to(ex - 28, 925); c.curve_to(ex - 10, 912, ex + 12, 912, ex + 30, 924)
            c.set_source_rgba(*rgb(CONTORNO)); c.set_line_width(4 if p["barba"] else 7); c.stroke()
        # sobrancelhas
        if expr == "triste":
            if lado < 0:
                c.move_to(ex - 24, 902); c.line_to(ex + 22, 888)
            else:
                c.move_to(ex - 22, 888); c.line_to(ex + 24, 902)
            contorno(c, 5)
        elif expr == "surpresa":
            c.move_to(ex - 24, 885); c.curve_to(ex - 8, 872, ex + 8, 872, ex + 24, 882); contorno(c, 5)
        else:
            c.move_to(ex - 24, 902); c.curve_to(ex - 8, 894, ex + 8, 894, ex + 24, 900); contorno(c, 8 if p["barba"] else 4)
    if p["oculos"]:
        for ex in (520, 600):
            elipse(c, ex, 952, 40, 36); contorno(c, 5)
            c.move_to(ex - 20, 935); c.line_to(ex - 5, 925); c.set_source_rgba(1, 1, 1, 0.8); c.set_line_width(4); c.stroke()
        c.move_to(560, 950); c.line_to(560, 948); contorno(c, 5)
    # nariz e boca
    c.move_to(560, 985); c.line_to(556, 1000); contorno(c, 3)
    if expr == "triste":
        c.move_to(540, 1032); c.curve_to(552, 1020, 568, 1020, 580, 1032); contorno(c, 4)
        dk = (t * 0.6) % 1   # gota de suor
        c.move_to(655, 890 + 40 * dk); c.curve_to(675, 920 + 40 * dk, 670, 940 + 40 * dk, 655, 940 + 40 * dk)
        c.curve_to(640, 940 + 40 * dk, 635, 920 + 40 * dk, 655, 890 + 40 * dk); preencher(c, "#9FD8FF", 3)
    elif expr == "surpresa":
        elipse(c, 560, 1030, 13, 17); preencher(c, "#C94F6D", 4)
    elif expr == "feliz":
        c.move_to(532, 1018); c.curve_to(545, 1050, 575, 1050, 588, 1018); c.close_path(); preencher(c, "#C94F6D", 4)
    else:
        c.move_to(540, 1022); c.curve_to(552, 1034, 568, 1034, 580, 1022); contorno(c, 4)
    # braço direito (segura o produto)
    k = ease_io(e.get("braco", 0.0))
    hx, hy = 760 + 90 * k, 1720 - 600 * k
    c.move_to(735, 1230); c.curve_to(820, 1330 - 40 * k, 840 - 20 * k, 1480 - 300 * k, hx, hy + 30)
    c.set_source_rgba(*rgb(CONTORNO)); c.set_line_width(64); c.set_line_cap(cairo.LINE_CAP_ROUND); c.stroke_preserve()
    c.set_source_rgba(*rgb(p["roupa"])); c.set_line_width(52); c.stroke()
    elipse(c, hx, hy, 36, 32); preencher(c, p["pele"], 5)
    # braço esquerdo (pulso: olhar o relógio)
    q = ease_io(e.get("pulso", 0.0))
    if q > 0:
        lx, ly = 360 + 50 * q, 1720 - 500 * q
        c.move_to(385, 1230); c.curve_to(300, 1330, 300 - 10 * q, 1480 - 200 * q, lx, ly + 20)
        c.set_source_rgba(*rgb(CONTORNO)); c.set_line_width(64); c.stroke_preserve()
        c.set_source_rgba(*rgb(p["roupa"])); c.set_line_width(52); c.stroke()
        elipse(c, lx + 10, ly - 10, 34, 30); preencher(c, p["pele"], 5)
    c.restore()
    return (hx, hy + bob), ((360 + 50 * q, 1720 - 500 * q + bob) if q > 0 else None)


def efeitos(c, t, expr):
    if expr == "feliz":
        for i in range(6):
            pr = (t * 0.5 + i / 6) % 1
            x = 560 + (240 + 40 * i % 80) * (1 if i % 2 else -1) + 30 * math.sin(t * 2 + i)
            y = 880 - pr * 380
            s = 0.8 + 0.3 * (i % 3)
            c.save(); c.translate(x, y); c.scale(s, s)
            c.move_to(0, 12); c.curve_to(-44, -20, -20, -52, 0, -24); c.curve_to(20, -52, 44, -20, 0, 12)
            c.set_source_rgba(1, 0.42, 0.6, 1 - pr); c.fill(); c.restore()
    elif expr == "triste":
        c.save(); c.translate(560, 690 + 8 * math.sin(t * 2))
        for dx, r in ((-60, 40), (0, 55), (60, 42)):
            c.arc(dx, 0, r, 0, 2 * math.pi)
        c.set_source_rgba(*rgb("#7C7F99", 0.9)); c.fill()
        for i in range(4):
            k = (t * 1.2 + i / 4) % 1
            c.move_to(-60 + i * 40, 40 + k * 90); c.line_to(-66 + i * 40, 60 + k * 90)
            c.set_source_rgba(*rgb("#7EC8F8", 1 - k)); c.set_line_width(6); c.stroke()
        c.restore()
    elif expr == "surpresa":
        for i in range(8):
            a = i * math.pi / 4 + t
            r1, r2 = 150, 185 + 15 * math.sin(t * 8 + i)
            c.move_to(560 + r1 * math.cos(a), 930 + r1 * math.sin(a)); c.line_to(560 + r2 * math.cos(a), 930 + r2 * math.sin(a))
            c.set_source_rgba(*rgb("#FFD60A")); c.set_line_width(8); c.stroke()


# =====================================================================
# CAMADAS (PIL): legenda, foto do produto, etiqueta de preço, cartão final
# =====================================================================
def foto_produto(o, tmp):
    local = RAIZ / "exemplos" / "fotos" / f"{o['id']}.jpg"
    if local.exists():
        return Image.open(local).convert("RGB")
    url = o.get("imagem")
    if url:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            p = tmp / "foto.img"
            p.write_bytes(urllib.request.urlopen(req, timeout=20).read())
            return Image.open(p).convert("RGB")
        except Exception as e:
            print(f"[historia] sem foto para {o['id']}: {e}")
    return None


def adesivo(foto, lado):
    """Foto do produto num adesivo branco arredondado com contorno."""
    s = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    d.rounded_rectangle([4, 4, lado - 5, lado - 5], radius=lado // 8, fill="white", outline=CONTORNO, width=max(4, lado // 60))
    if foto is not None:
        f = foto.copy(); f.thumbnail((int(lado * 0.82), int(lado * 0.82)))
        s.paste(f, ((lado - f.width) // 2, (lado - f.height) // 2))
    return s


def colar(img, camada, cx, cy, escala=1.0, ang=0.0, sombra=True):
    if escala <= 0.02:
        return
    w = max(2, int(camada.width * escala)); h = max(2, int(camada.height * escala))
    cam = camada.resize((w, h), Image.LANCZOS)
    if ang:
        cam = cam.rotate(ang, resample=Image.BICUBIC, expand=True)
    x, y = int(cx - cam.width / 2), int(cy - cam.height / 2)
    if sombra:
        sb = Image.new("RGBA", cam.size, (0, 0, 0, 0))
        sb.putalpha(cam.getchannel("A").point(lambda v: int(v * 0.3)))
        img.alpha_composite(sb, (max(0, x + 12), max(0, y + 14)) if x + 12 >= 0 and y + 14 >= 0 else (0, 0))
    if x < 0 or y < 0 or x + cam.width > W or y + cam.height > H:
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0)); base.paste(cam, (x, y), cam); img.alpha_composite(base)
    else:
        img.alpha_composite(cam, (x, y))


def legenda(img, l1, l2, k):
    if k <= 0 or not (l1 or l2):
        return
    cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(cam)
    f1 = V._f("painel", 120)
    while d.textlength(l1, font=f1) > W - 2 * V.M and f1.size > 60:
        f1 = V._f("painel", f1.size - 6)
    d.text((V.M, 120), l1, font=f1, fill="white", stroke_width=10, stroke_fill=V.TINTA)
    if l2:
        f2 = V._f("painel", 86)
        while d.textlength(l2, font=f2) > W - 2 * V.M - 40 and f2.size > 50:
            f2 = V._f("painel", f2.size - 4)
        V._etiqueta(d, V.M, 260, l2, f2, fundo=V.AMAR, cor=V.TINTA, pad=(20, 10))
    if k < 1:
        cam.putalpha(cam.getchannel("A").point(lambda v: int(v * k)))
    img.alpha_composite(cam, (0, int(40 * (1 - k))))


def etiqueta_preco(o, foto):
    cw, ch = 940, 300
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, cw - 1, ch - 1], radius=34, fill="white", outline=V.TINTA, width=6)
    if foto is not None:
        f = foto.copy(); f.thumbnail((240, 240))
        card.paste(f, (30 + (240 - f.width) // 2, 30 + (240 - f.height) // 2))
    x = 300
    ft = V._f("texto7", 34)
    for i, ln in enumerate(V._quebrar(d, o["titulo"], ft, cw - x - 30, 2)):
        d.text((x, 26 + i * 42), ln, font=ft, fill=V.TINTA)
    p = V._pct(o)
    fa = V._f("mono", 34)
    if p:
        ta = "DE " + V._brl(float(o["preco_antigo"]))
        d.text((x, 124), ta, font=fa, fill=V.CINZA)
        tw = d.textlength(ta, font=fa)
        d.line([x + 60, 144, x + tw, 144], fill=V.VERM, width=4)
    V._etiqueta(d, x, 176, V._brl(float(o["preco"])), V._f("painel", 84), fundo=V.AMAR, pad=(18, 8))
    if p:
        fp = V._f("painel", 70)
        t = f"−{p}%"
        tw = d.textlength(t, font=fp)
        V._etiqueta(d, cw - 40 - tw - 36, 184, t, fp, fundo=V.VERM, cor=V.BRANCO, pad=(18, 6))
    return card


def cena_cta(o, fim, td):
    q = I.Quadro(V.VERM)
    q.camada(lambda dr, c: dr.text((V.M, 380), fim[0], font=V._f("painel", 170), fill=V.BRANCO), td, 0.0)
    q.camada(lambda dr, c: dr.text((V.M, 560), fim[1], font=V._f("painel", 210), fill=V.TINTA), td, 0.15)
    q.camada(lambda dr, c: dr.text((V.M, 850), "Esse achadinho está no", font=V._f("texto7", 52), fill=V.BRANCO), td, 0.45)
    q.camada(lambda dr, c: dr.text((V.M, 920), "DESCONTOU.", font=V._f("painel", 140), fill=V.BRANCO), td, 0.6)
    q.camada(lambda dr, c: V._etiqueta(dr, V.M, 1120, "LINK NA BIO", V._f("painel", 150), fundo=V.AMAR, pad=(32, 18)), td, 0.85); q.camada(lambda dr, c: dr.text((V.M, 1330), "CURTE E SEGUE A PÁGINA!", font=V._f("texto7", 52), fill=V.BRANCO), td, 1.0)

    def rod(dr, c):
        dr.text((V.M, 1400), V.SITE, font=V._f("mono6", 54), fill=V.BRANCO)
        dr.text((V.M, 1480), V.INSTAGRAM, font=V._f("mono", 48), fill=V.BRANCO)
        dr.line([V.M, 1720, W - V.M, 1720], fill=V.BRANCO, width=3)
        dr.text((V.M, 1750), f"#publi · Links de afiliado · {o['loja']} · Preço pode mudar", font=V._f("mono", 30), fill=V.BRANCO)
    q.camada(rod, td, 1.1)
    return q.img


def cairo_para_pil(surf):
    return Image.frombuffer("RGBA", (W, H), bytes(surf.get_data()), "raw", "BGRA", 0, 1)


CAMERA = {"problema": (560, 1080, 1.22), "descoberta": (560, 860, 1.12), "uso": (610, 1060, 1.3)}


class Filme:
    def __init__(self, o, r, foto):
        self.o, self.r, self.foto = o, r, foto
        self.p = PERSONAGENS[r["quem"]]
        self.cen = Cenario(r["onde"], r["noite"], r["seed"])
        self.adesivo = adesivo(foto, 300)
        self.grande = adesivo(foto, 560)
        self.preco = etiqueta_preco(o, foto)

    def quadro(self, cena, t, td, dur):
        r = self.r
        if cena["cena"] == "cta":
            return cena_cta(self.o, r["fim"], td)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surf)
        cx, cy, z0 = CAMERA[cena["cena"]]
        z = z0 * (1 + 0.04 * td / max(dur, 1))
        c.translate(W / 2, H / 2 + 120); c.scale(z, z); c.translate(-cx, -cy)
        self.cen.fundo(c, t)
        if cena["cena"] == "descoberta":   # raios atrás do produto e do personagem
            k = ease(td / 0.5)
            ox, oy = c.device_to_user(540, 620)
            c.save(); c.translate(ox, oy); c.rotate(t * 0.6)
            for i in range(16):
                a = i * math.pi / 8
                c.move_to(0, 0); c.line_to(1400 * math.cos(a - 0.09), 1400 * math.sin(a - 0.09))
                c.line_to(1400 * math.cos(a + 0.09), 1400 * math.sin(a + 0.09)); c.close_path()
                c.set_source_rgba(1, 0.84, 0.04, 0.45 * k); c.fill()
            c.restore()
        e = {"anda": r["onde"] == "parque"}
        if cena["cena"] == "problema":
            e["expr"] = "triste" if td > 0.5 else "neutro"
        elif cena["cena"] == "descoberta":
            e["expr"] = "surpresa"
        else:
            e["expr"] = "feliz"
            if r["pulso"]:
                e["pulso"] = min(1.0, td / 0.6)
            else:
                e["braco"] = min(1.0, td / 0.6)
        mao, pulso = personagem(c, t, self.p, e)
        self.cen.frente(c, t)
        efeitos(c, t, e["expr"])
        mao_d = c.user_to_device(mao[0], mao[1] - 150)
        pulso_d = c.user_to_device(pulso[0] + 10, pulso[1] - 10) if pulso else None
        img = cairo_para_pil(surf).copy()
        if cena["cena"] == "descoberta":
            k = ease_io(td / 0.45)
            pop = 1 + 0.15 * math.sin(math.pi * min(td / 0.45, 1)) if td < 0.45 else 1 + 0.02 * math.sin(td * 4)
            colar(img, self.grande, 540, 620, 0.88 * k * pop, 3 * math.sin(td * 2))
        elif cena["cena"] == "uso":
            k = ease(td / 0.5)
            if pulso_d:
                colar(img, self.adesivo, max(170, pulso_d[0] - 60), pulso_d[1] - 230, 0.72 * k * z, -6 + 3 * math.sin(td * 3))
            else:
                colar(img, self.adesivo, mao_d[0], mao_d[1], 0.9 * k * z, -8 + 4 * math.sin(td * 3))
            kp = ease((td - 0.6) / 0.4)
            if kp > 0:
                colar(img, self.preco, 540 + int((1 - kp) * 900), 1600, 1.0)
        legenda(img, cena["l1"], cena["l2"], ease(td / 0.35))
        return img


# =====================================================================
# MONTAGEM
# =====================================================================
def _narrar(texto, destino):
    try:
        return I.narrar(texto, destino)
    except Exception as e:
        print(f"[historia] sem voz ({type(e).__name__}); usando silêncio")
        return np.zeros(int(SR * max(1.6, 0.075 * len(texto))))


def gerar(o, destino: Path, quadros_max=None):
    r = montar_roteiro(o)
    tmp = Path(tempfile.mkdtemp(prefix="historia-"))
    try:
        foto = foto_produto(o, tmp)
        filme = Filme(o, r, foto)
        falas = [_narrar(c["fala"], tmp / f"f{i}.wav") for i, c in enumerate(r["cenas"])]
        lead, respiro = 0.15, 0.35
        dur = [max(2.0, round((lead + len(f) / SR + respiro) * FPS) / FPS) for f in falas]
        dur[-1] += 1.0
        total = sum(dur)
        n = int(round(total * SR))
        voz = np.zeros(n); ini = 0.0
        for i, f in enumerate(falas):
            off = int((ini + lead) * SR); k = min(len(f), n - off)
            voz[off:off + k] += f[:k]; ini += dur[i]
        tr = I.trilha(total, bpm=96)
        tr = np.pad(tr, (0, max(0, n - len(tr))))[:n]
        env = np.convolve(np.abs(voz), np.ones(2205) / 2205, mode="same")
        mix = voz + tr * 0.26 * (1 - 0.6 * np.clip(env / 0.05, 0, 1))
        mix /= max(np.max(np.abs(mix)), 1e-9) / 0.92
        wav = tmp / "audio.wav"
        I.gravar(wav, mix)
        destino.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                 "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast",
                                 "-crf", "26", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest",
                                 "-movflags", "+faststart", str(destino)], stdin=subprocess.PIPE)
        tg, feitos = 0.0, 0
        for cena, d in zip(r["cenas"], dur):
            for qd in range(int(round(d * FPS))):
                if quadros_max and feitos >= quadros_max:
                    break
                proc.stdin.write(filme.quadro(cena, tg + qd / FPS, qd / FPS, d).convert("RGB").tobytes())
                feitos += 1
            tg += d
        proc.stdin.close(); proc.wait()
        destino.with_suffix(".txt").write_text(legenda_post(o, r), encoding="utf-8")
        print(f"[ok] {destino} — {total:.1f} s, roteiro {r['tipo']} ({r['quem']} / {r['onde']})")
        return r
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def legenda_post(o, r):
    p = V._pct(o)
    tit = f"{(r['fim'][0] + ' ' + r['fim'][1].rstrip('.')).capitalize()} {EMOJI.get(r['tipo'], '✨')} {r['nome']}"
    if p:
        tit += f" com {p}% OFF"
    linhas = [tit[:95]]
    linhas.append(f"De {V._brl(float(o['preco_antigo']))} por {V._brl(float(o['preco']))} (-{p}%)" if p
                  else f"Por {V._brl(float(o['preco']))}")
    linhas += [f"🛒 Na {o['loja']}", "", "❤️ Curte o vídeo e segue a página pra não perder nenhuma oferta!", "👉 Link na bio: descontouofertas.com.br",
               "⚠️ Preço pode mudar a qualquer momento",
               f"#publi #achadinhos #anime #{o.get('nicho', 'ofertas')} #promoção", "", f"Link direto: {o['link']}"]
    return "\n".join(linhas) + "\n"


def slug(s):
    s = _sem_acento(s)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:50]


def recente(o, horas=30):
    try:
        q = datetime.fromisoformat(o["adicionado"].replace("Z", "+00:00"))
    except Exception:
        return False
    return (datetime.now(timezone.utc) - q).total_seconds() <= horas * 3600


def lote(n):
    dados = json.loads(OFERTAS.read_text(encoding="utf-8"))["ofertas"]
    reg = json.loads(REGISTRO.read_text(encoding="utf-8")) if REGISTRO.exists() else {}
    ids = {o["id"] for o in dados}
    agora = datetime.now(timezone.utc)
    # limpeza: ofertas que saíram do site ou vídeos com mais de DIAS_GUARDAR dias
    for pid, info in list(reg.items()):
        velho = (agora - datetime.fromisoformat(info["gerado"].replace("Z", "+00:00"))).days >= DIAS_GUARDAR
        if pid not in ids or velho:
            for ext in (".mp4", ".txt"):
                (PASTA / (info["arquivo"] + ext)).unlink(missing_ok=True)
            reg.pop(pid)
    cand = []
    for o in dados:
        if not float(o.get("preco") or 0) or not recente(o):
            continue
        info = reg.get(o["id"])
        if info and abs(float(info["preco"]) - float(o["preco"])) <= 0.02 * float(o["preco"]):
            continue
        cand.append(o)
    # mais desconto primeiro, alternando nichos
    cand.sort(key=lambda o: -V._pct(o))
    ordem, vistos = [], {}
    for o in cand:
        vistos.setdefault(o.get("nicho"), []).append(o)
    while any(vistos.values()) and len(ordem) < n:
        for nicho in list(vistos):
            if vistos[nicho] and len(ordem) < n:
                ordem.append(vistos[nicho].pop(0))
    for o in ordem:
        nome = f"{slug(o['titulo'])}-{o['id'][-8:]}"
        antigo = reg.get(o["id"])
        if antigo and antigo["arquivo"] != nome:
            for ext in (".mp4", ".txt"):
                (PASTA / (antigo["arquivo"] + ext)).unlink(missing_ok=True)
        try:
            r = gerar(o, PASTA / f"{nome}.mp4")
        except Exception as e:
            print(f"[historia] falhou {o['id']}: {e}")
            continue
        reg[o["id"]] = {"arquivo": nome, "preco": o["preco"], "roteiro": r["tipo"],
                        "gerado": agora.strftime("%Y-%m-%dT%H:%M:%SZ")}
    REGISTRO.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[historia] {len(ordem)} geradas; {len(reg)} no total")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lote", type=int)
    ap.add_argument("--id")
    ap.add_argument("--quadros", type=int)
    ap.add_argument("saida", nargs="?")
    a = ap.parse_args()
    if a.lote:
        lote(a.lote)
    else:
        ofs = {o["id"]: o for o in json.loads(OFERTAS.read_text(encoding="utf-8"))["ofertas"]}
        gerar(ofs[a.id], Path(a.saida or f"{a.id}.mp4"), a.quadros)
