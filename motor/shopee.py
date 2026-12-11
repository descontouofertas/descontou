"""Cliente da Shopee Affiliate Open API (Brasil).

Autenticação (documentação da Shopee Affiliate Open Platform):
    Authorization: SHA256 Credential=<AppId>, Timestamp=<ts>, Signature=<assinatura>
    assinatura = sha256( AppId + Timestamp + Payload + Secret ) em hexadecimal
onde Payload é exatamente o corpo JSON enviado.
"""
import hashlib
import json
import time
import urllib.request

from config import SHOPEE_ENDPOINT, RESULTADOS_POR_BUSCA

QUERY_OFERTAS = """
query Busca($keyword: String, $page: Int, $limit: Int, $sortType: Int) {
  productOfferV2(keyword: $keyword, page: $page, limit: $limit, sortType: $sortType) {
    nodes {
      itemId
      productName
      commissionRate
      priceMin
      priceMax
      priceDiscountRate
      sales
      ratingStar
      imageUrl
      offerLink
      productLink
      shopName
    }
    pageInfo { hasNextPage }
  }
}
""".strip()

# sortType 2 = mais vendidos (ordem usada pela Shopee na Open API)
ORDEM_MAIS_VENDIDOS = 2


class ErroShopee(Exception):
    pass


def assinar(app_id: str, secret: str, payload: str, ts: int) -> str:
    base = f"{app_id}{ts}{payload}{secret}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


class ClienteShopee:
    def __init__(self, app_id: str, secret: str, endpoint: str = SHOPEE_ENDPOINT, transporte=None):
        if not app_id or not secret:
            raise ErroShopee("Faltam SHOPEE_APP_ID e/ou SHOPEE_SECRET.")
        self.app_id, self.secret, self.endpoint = str(app_id), secret, endpoint
        self._transporte = transporte or self._post_http

    def _post_http(self, url, corpo: bytes, headers: dict) -> dict:
        req = urllib.request.Request(url, data=corpo, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def consultar(self, query: str, variaveis: dict) -> dict:
        payload = json.dumps({"query": query, "variables": variaveis}, separators=(",", ":"), ensure_ascii=False)
        ts = int(time.time())
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"SHA256 Credential={self.app_id}, Timestamp={ts}, Signature={assinar(self.app_id, self.secret, payload, ts)}",
        }
        resp = self._transporte(self.endpoint, payload.encode("utf-8"), headers)
        if resp.get("errors"):
            raise ErroShopee(json.dumps(resp["errors"], ensure_ascii=False)[:500])
        return resp.get("data") or {}

    def buscar(self, palavra: str, limite: int = RESULTADOS_POR_BUSCA) -> list:
        dados = self.consultar(QUERY_OFERTAS, {
            "keyword": palavra, "page": 1, "limit": limite, "sortType": ORDEM_MAIS_VENDIDOS,
        })
        return ((dados.get("productOfferV2") or {}).get("nodes")) or []


def normalizar(no: dict, nicho: str) -> dict | None:
    """Converte um item da Shopee para o formato interno do motor."""
    try:
        preco = float(no.get("priceMin") or 0)
        desconto = int(float(no.get("priceDiscountRate") or 0))
        comissao = float(no.get("commissionRate") or 0)
        link = no.get("offerLink") or ""
    except (TypeError, ValueError):
        return None
    if preco <= 0 or not link.startswith("https://"):
        return None
    preco_antigo = round(preco / (1 - desconto / 100), 2) if 0 < desconto < 100 else 0.0
    return {
        "id": f"shopee-{no.get('itemId')}",
        "titulo": (no.get("productName") or "").strip()[:90],
        "nicho": nicho,
        "loja": "Shopee",
        "preco": round(preco, 2),
        "preco_antigo": preco_antigo,
        "desconto": desconto,
        "comissao": comissao,
        "vendas": int(no.get("sales") or 0),
        "nota": float(no.get("ratingStar") or 0),
        "link": link,
        "imagem": no.get("imageUrl") or "",
        "loja_vendedor": no.get("shopName") or "",
    }
