"""Publica 1 Short por rodada no canal @descontouofertas (YouTube Data API v3).

Ordem: produtos (vídeos de prontos/) intercalando os nichos, e 1 Short "comercial" do site
(promos/promo-N.mp4) a cada CICLO envios. Rodado pelo .github/workflows/youtube.yml ~6x por dia
(a cota grátis da API permite ~6 envios por dia).

Precisa dos segredos do GitHub: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN.
    python motor/youtube.py            # publica o próximo
    python motor/youtube.py --simular  # só mostra o que publicaria
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARQ_ESTADO = RAIZ / "dados" / "youtube.json"
ARQ_VIDEOS = RAIZ / "dados" / "videos.json"
ARQ_SITE = RAIZ / "site" / "ofertas.json"
PRONTOS = RAIZ / "prontos"
PROMOS = RAIZ / "promos"
SITE_YT = "https://descontouofertas.com.br/?utm_source=youtube&utm_medium=shorts"
CICLO = 6            # a cada 6 envios, 1 é o comercial do site (5 produtos + 1 comercial)
CATEGORIA = "26"     # Howto & Style
CANAL = "UCv0sx_7zvjvE3txKcfu_jMQ"   # @descontouofertas — só publica neste canal


def ler(p: Path, padrao):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return padrao


def agora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def pct(o: dict) -> int:
    try:
        if o.get("preco") and o.get("preco_antigo") and o["preco_antigo"] > o["preco"]:
            return round((1 - o["preco"] / o["preco_antigo"]) * 100)
    except (TypeError, ZeroDivisionError):
        pass
    return 0


def preco_recente(o: dict, horas: int = 30) -> bool:
    """O vídeo mostra o preço: só publica se o preço foi conferido há pouco (Amazon não mostra preço)."""
    if o.get("sem_preco") or not o.get("preco"):
        return True
    try:
        quando = datetime.strptime(o.get("adicionado", "")[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return (datetime.now(timezone.utc) - quando).total_seconds() <= horas * 3600


def fila_produtos(estado: dict) -> list:
    """Vídeos prontos de ofertas que ainda estão no site e ainda não foram para o YouTube."""
    site = {o["id"]: o for o in ler(ARQ_SITE, {}).get("ofertas", [])}
    videos = ler(ARQ_VIDEOS, {})
    enviados = estado.get("enviados", {})
    fila = []
    for oid, v in videos.items():
        arq = PRONTOS / v.get("arquivo", "")
        if oid in site and oid not in enviados and arq.is_file() and preco_recente(site[oid]):
            fila.append((site[oid], arq))
    # maior desconto primeiro, intercalando os nichos
    fila.sort(key=lambda x: pct(x[0]), reverse=True)
    por, ordem = {}, []
    for item in fila:
        por.setdefault(item[0]["nicho"], []).append(item)
    ultimo = estado.get("ultimo_nicho")
    while any(por.values()):
        for n in sorted(por, key=lambda k: k == ultimo):
            if por[n]:
                ordem.append(por[n].pop(0))
    return ordem


def proximo(estado: dict):
    """Devolve (tipo, chave, arquivo, titulo, descricao) ou None."""
    n = estado.get("contador", 0)
    promos = sorted(PROMOS.glob("promo-*.mp4")) if PROMOS.exists() else []
    fila = fila_produtos(estado)
    quer_promo = promos and (n % CICLO == CICLO - 1 or not fila)
    if quer_promo:
        i = estado.get("promo_idx", 0) % len(promos)
        arq = promos[i]
        txt = arq.with_suffix(".txt").read_text(encoding="utf-8")
        titulo, _, desc = txt.partition("\n---\n")
        desc = desc.replace("https://descontouofertas.com.br", SITE_YT)
        return "promo", f"promo:{arq.stem}:{agora()[:10]}", arq, titulo.strip(), desc.strip()
    if not fila:
        return None
    o, arq = fila[0]
    p = pct(o)
    base = o["titulo"]
    titulo = f"🔥 {base} com {p}% OFF #shorts" if p >= 10 else f"🔥 {base} — achadinho do dia #shorts"
    if len(titulo) > 100:
        titulo = titulo[:97] + "…"
    legenda = arq.with_suffix(".txt")
    desc = legenda.read_text(encoding="utf-8") if legenda.is_file() else ""
    try:
        dia = datetime.strptime(o.get("adicionado", "")[:10], "%Y-%m-%d").strftime("%d/%m")
        desc += f"\n📅 Preço conferido em {dia}. Pode mudar a qualquer momento."
    except ValueError:
        pass
    desc += f"\n\n🛒 Todas as ofertas do dia: {SITE_YT}"
    desc += "\n📸 Instagram: @descontouofertas__"
    return "produto", o["id"], arq, titulo, desc


def token() -> str:
    dados = urllib.parse.urlencode({
        "client_id": os.environ["YT_CLIENT_ID"],
        "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", dados, timeout=30) as r:
        return json.load(r)["access_token"]


def canal_autorizado(acesso: str) -> str:
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=id&mine=true",
                                 headers={"Authorization": f"Bearer {acesso}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        itens = json.load(r).get("items", [])
    return itens[0]["id"] if itens else ""


def enviar(acesso: str, arq: Path, titulo: str, desc: str) -> str:
    meta = {
        "snippet": {"title": titulo, "description": desc[:4900], "categoryId": CATEGORIA,
                    "defaultLanguage": "pt-BR", "defaultAudioLanguage": "pt-BR",
                    "tags": ["achadinhos", "promoção", "ofertas", "shopee", "mercado livre", "descontou"]},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False},
    }
    limite = uuid.uuid4().hex
    corpo = (f"--{limite}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
             f"{json.dumps(meta, ensure_ascii=False)}\r\n--{limite}\r\nContent-Type: video/mp4\r\n\r\n").encode()
    corpo += arq.read_bytes() + f"\r\n--{limite}--\r\n".encode()
    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=multipart&part=snippet,status",
        data=corpo, method="POST",
        headers={"Authorization": f"Bearer {acesso}", "Content-Type": f"multipart/related; boundary={limite}"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)["id"]


def main() -> int:
    simular = "--simular" in sys.argv
    estado = ler(ARQ_ESTADO, {"enviados": {}, "contador": 0, "promo_idx": 0})
    prox = proximo(estado)
    if not prox:
        print("[youtube] nada novo para publicar")
        return 0
    tipo, chave, arq, titulo, desc = prox
    print(f"[youtube] próximo: {tipo} | {titulo} | {arq.name}")
    if simular:
        return 0
    if not all(os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")):
        print("[youtube] segredos YT_* ainda não configurados — nada enviado")
        return 0
    try:
        acesso = token()
        canal = canal_autorizado(acesso)
        if canal != CANAL:
            print(f"[youtube] BLOQUEADO: a autorização é do canal {canal or '(nenhum)'}, não do @descontouofertas ({CANAL})")
            return 1
        vid = enviar(acesso, arq, titulo, desc)
    except urllib.error.HTTPError as e:
        corpo = e.read().decode("utf-8", "ignore")[:500]
        print(f"[youtube] erro {e.code}: {corpo}")
        return 0 if "quota" in corpo.lower() else 1
    estado.setdefault("enviados", {})[chave] = {"quando": agora(), "video": vid, "arquivo": arq.name, "tipo": tipo}
    estado["contador"] = estado.get("contador", 0) + 1
    if tipo == "promo":
        estado["promo_idx"] = estado.get("promo_idx", 0) + 1
    else:
        nicho = next((o["nicho"] for o in ler(ARQ_SITE, {}).get("ofertas", []) if o["id"] == chave), None)
        estado["ultimo_nicho"] = nicho
    ARQ_ESTADO.parent.mkdir(parents=True, exist_ok=True)
    ARQ_ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[youtube] publicado: https://youtube.com/shorts/{vid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
