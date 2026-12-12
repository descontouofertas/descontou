"""Ajusta o texto da narração para a voz brasileira pronunciar certo nomes em inglês, marcas e unidades.

A voz (edge-tts, pt-BR) lê tudo "à portuguesa": "Air Fryer" vira "a-ir fri-er". Aqui o texto falado
é reescrito como um brasileiro fala ("ér fráier"). Só o áudio muda: legendas e telas usam o texto original.
Para corrigir ou acrescentar uma palavra, edite PALAVRAS (a chave é procurada sem diferenciar maiúsculas).
"""
import re

# termos compostos primeiro (a ordem importa)
PALAVRAS = [
    ("air fryer", "ér fráier"),
    ("airfryer", "ér fráier"),
    ("fire tv stick", "fáier tí vi stíque"),
    ("echo dot", "éco dóte"),
    ("echo pop", "éco póp"),
    ("smart speaker", "ismárti ispíker"),
    ("smartwatch", "ismártiuóti"),
    ("smart tv", "ismárti tí vi"),
    ("bluetooth", "blutúfi"),
    ("dry fit", "drai fíti"),
    ("slim fit", "islím fíti"),
    ("polo wear", "pólo uér"),
    ("kindle", "kíndou"),
    ("alexa", "aléxa"),
    ("stanley", "istênlei"),
    ("quencher", "quéntcher"),
    ("rose quartz", "rôuz cuórtz"),
    ("cerave", "cerávi"),
    ("jbl", "jota bê éle"),
    ("tune", "tiún"),
    ("shopee", "xópi"),
    ("amazon", "amazôn"),
    ("mop", "mópi"),
    ("wi-fi", "uai fai"),
    ("wifi", "uai fai"),
    ("usb", "u ésse bê"),
    ("led", "léde"),
    ("kit", "kíti"),
    ("max titanium", "max titânium"),
    ("aladdin", "aladím"),
    ("havaianas", "havaianas"),
]

UNIDADES = [
    (r"(\d+),(\d+)\s*[lL]\b", lambda m: f"{m[1]} vírgula {m[2]} litros"),
    (r"(\d+)\s*[lL]\b", lambda m: f"{m[1]} {'litro' if m[1] == '1' else 'litros'}"),
    (r"(\d+)\s*ml\b", lambda m: f"{m[1]} mililitros"),
    (r"(\d+)\s*kg\b", lambda m: f"{m[1]} quilos"),
    (r"(\d+)\s*g\b", lambda m: f"{m[1]} gramas"),
    (r"(\d+)\s*[wW]\b", lambda m: f"{m[1]} uótis"),
    (r"(\d+)\s*GB\b", lambda m: f"{m[1]} gigas"),
    (r"(\d+)\s*cm\b", lambda m: f"{m[1]} centímetros"),
    (r"(\d+)x(\d+)", lambda m: f"{m[1]} por {m[2]}"),
    (r"\b1ª", lambda m: "primeira"), (r"\b2ª", lambda m: "segunda"), (r"\b3ª", lambda m: "terceira"),
    (r"\b4ª", lambda m: "quarta"), (r"\b5ª", lambda m: "quinta"), (r"\b11ª", lambda m: "décima primeira"),
    (r"(\d+)\s*em\s*1\b", lambda m: f"{m[1]} em um"),
    (r"(\d+)º", lambda m: f"{m[1]} graus"),
    (r"(\d+)BT\b", lambda m: f"{m[1]} bê tê"),
]


def falado(texto: str) -> str:
    t = texto
    for padrao, troca in UNIDADES:
        t = re.sub(padrao, troca, t)
    for chave, som in PALAVRAS:
        t = re.sub(r"(?<![\wÀ-ÿ])" + re.escape(chave) + r"(?![\wÀ-ÿ])", som, t, flags=re.IGNORECASE)
    return t


if __name__ == "__main__":
    import sys
    print(falado(" ".join(sys.argv[1:]) or "Air Fryer 6,5L Forno Elétrico 3 em 1. Está com preço baixo na Amazon."))
