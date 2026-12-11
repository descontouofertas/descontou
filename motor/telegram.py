"""Envio de ofertas para o canal do Telegram via Bot API."""
import html
import json
import urllib.request


def brl(v: float) -> str:
    s = f"{v:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def legenda(o: dict) -> str:
    t = html.escape(o["titulo"])
    linhas = [f"🔥 <b>DESCONTOU!</b> {t}", ""]
    if o.get("preco_antigo"):
        pct = round((1 - o["preco"] / o["preco_antigo"]) * 100)
        linhas.append(f"❌ De <s>{brl(o['preco_antigo'])}</s>")
        linhas.append(f"✅ Por <b>{brl(o['preco'])}</b>  (-{pct}%)")
    else:
        linhas.append(f"✅ Por <b>{brl(o['preco'])}</b>")
    if o.get("cupom"):
        linhas.append(f"🎟️ Cupom: <code>{html.escape(o['cupom'])}</code>")
    linhas += ["", f"🛒 {html.escape(o['loja'])}", f"#{o['nicho']} #oferta", "",
               "<i>Link de afiliado. Preço pode mudar a qualquer momento.</i>"]
    return "\n".join(linhas)


class Telegram:
    def __init__(self, token: str, chat_id: str, transporte=None):
        self.token, self.chat_id = token, chat_id
        self._transporte = transporte or self._post

    def _post(self, metodo: str, dados: dict) -> dict:
        url = f"https://api.telegram.org/bot{self.token}/{metodo}"
        req = urllib.request.Request(url, data=json.dumps(dados).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())

    def enviar(self, o: dict) -> bool:
        botao = {"inline_keyboard": [[{"text": "🛒 Pegar oferta", "url": o["link"]}]]}
        base = {"chat_id": self.chat_id, "parse_mode": "HTML", "reply_markup": botao}
        try:
            if o.get("imagem"):
                r = self._transporte("sendPhoto", {**base, "photo": o["imagem"], "caption": legenda(o)})
                if r.get("ok"):
                    return True
            r = self._transporte("sendMessage", {**base, "text": legenda(o), "disable_web_page_preview": False})
            return bool(r.get("ok"))
        except Exception as e:  # um erro no Telegram nunca derruba a rodada
            print(f"[telegram] falhou para {o['id']}: {e}")
            return False
