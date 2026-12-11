"""Testes do motor (sem internet): python -m unittest discover -s motor/tests"""
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from argparse import Namespace
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main  # noqa: E402
import selecao  # noqa: E402
from shopee import assinar, normalizar, ClienteShopee  # noqa: E402
from telegram import Telegram, legenda, brl  # noqa: E402


def no(item, nome, preco, desc, vendas=500, nota=4.8, com="0.08"):
    return {"itemId": item, "productName": nome, "priceMin": str(preco), "priceMax": str(preco),
            "priceDiscountRate": desc, "sales": vendas, "ratingStar": str(nota), "commissionRate": com,
            "imageUrl": f"https://cf.shopee.com.br/file/{item}", "offerLink": f"https://s.shopee.com.br/{item}",
            "productLink": f"https://shopee.com.br/p/{item}", "shopName": "Loja"}


class TestShopee(unittest.TestCase):
    def test_assinatura(self):
        esperado = hashlib.sha256(b"123" + b"1700000000" + b'{"a":1}' + b"seg").hexdigest()
        self.assertEqual(assinar("123", "seg", '{"a":1}', 1700000000), esperado)

    def test_cabecalho_e_corpo(self):
        visto = {}
        def fake(url, corpo, headers):
            visto.update(url=url, corpo=corpo.decode(), headers=headers)
            return {"data": {"productOfferV2": {"nodes": [no(1, "Air fryer", 200, 40)]}}}
        c = ClienteShopee("999", "s3cr3t", transporte=fake)
        nos = c.buscar("air fryer", 10)
        self.assertEqual(len(nos), 1)
        h = visto["headers"]["Authorization"]
        self.assertTrue(h.startswith("SHA256 Credential=999, Timestamp="))
        ts = h.split("Timestamp=")[1].split(",")[0]
        sig = h.split("Signature=")[1]
        self.assertEqual(sig, assinar("999", "s3cr3t", visto["corpo"], int(ts)))
        self.assertEqual(json.loads(visto["corpo"])["variables"]["keyword"], "air fryer")

    def test_normalizar(self):
        o = normalizar(no(5, "Sérum vitamina C", 60, 40), "beleza")
        self.assertEqual(o["id"], "shopee-5")
        self.assertEqual(o["preco_antigo"], 100.0)
        self.assertEqual(o["comissao"], 0.08)
        self.assertIsNone(normalizar({**no(6, "x", 0, 10)}, "casa"))
        self.assertIsNone(normalizar({**no(7, "x", 10, 10), "offerLink": "javascript:alert(1)"}, "casa"))


class TestSelecao(unittest.TestCase):
    def test_filtros(self):
        base = normalizar(no(1, "Fone", 100, 30), "tech")
        self.assertTrue(selecao.passa_filtros(base))
        self.assertFalse(selecao.passa_filtros({**base, "desconto": 10}))
        self.assertFalse(selecao.passa_filtros({**base, "nota": 4.0}))
        self.assertFalse(selecao.passa_filtros({**base, "vendas": 5}))
        self.assertFalse(selecao.passa_filtros({**base, "preco": 5}))

    def test_queda_real(self):
        h = {}
        t0 = datetime(2026, 12, 1, tzinfo=timezone.utc)
        for d, p in enumerate([100, 100, 102, 98]):
            selecao.registrar_preco(h, "x", p, t0 + timedelta(days=d))
        self.assertEqual(selecao.queda_real(h, "x", 80, "2026-12-10"), 20.0)
        self.assertIsNone(selecao.queda_real({}, "y", 80, "2026-12-10"))

    def test_desconto_falso_perde_pontos(self):
        o = normalizar(no(1, "Fone", 100, 40), "tech")
        verdadeiro = selecao.pontuar({**o, "queda_real": 25})
        falso = selecao.pontuar({**o, "queda_real": 0})
        self.assertGreater(verdadeiro, falso)

    def test_cota_por_nicho_e_repetidos(self):
        c = []
        for i in range(30):
            c.append({"id": f"c{i}", "titulo": f"Casa produto {i}", "nicho": "casa", "pontos": 100 - i})
        for i in range(5):
            c.append({"id": f"t{i}", "titulo": f"Tech item {i}", "nicho": "tech", "pontos": 10 - i})
        c.append({"id": "dup", "titulo": "Casa produto 0", "nicho": "casa", "pontos": 99.5})
        r = selecao.escolher(c, 10)
        self.assertEqual(len(r), 10)
        self.assertNotIn("dup", [o["id"] for o in r])
        self.assertGreaterEqual(sum(o["nicho"] == "tech" for o in r), 2)


class TestTelegram(unittest.TestCase):
    def test_brl(self):
        self.assertEqual(brl(1299.9), "R$ 1.299,90")

    def test_legenda_escapa_html(self):
        o = {"titulo": "Kit <b>2</b> & mais", "preco": 50, "preco_antigo": 100, "loja": "Shopee", "nicho": "casa", "link": "https://x"}
        t = legenda(o)
        self.assertIn("&lt;b&gt;2&lt;/b&gt; &amp; mais", t)
        self.assertIn("(-50%)", t)

    def test_envio_com_foto_e_fallback(self):
        chamadas = []
        def fake(metodo, dados):
            chamadas.append(metodo)
            return {"ok": metodo == "sendMessage"}
        o = {"id": "1", "titulo": "X", "preco": 10, "preco_antigo": 0, "loja": "Shopee", "nicho": "casa",
             "link": "https://s.shopee.com.br/1", "imagem": "https://img"}
        self.assertTrue(Telegram("t", "c", transporte=fake).enviar(o))
        self.assertEqual(chamadas, ["sendPhoto", "sendMessage"])


class TestRodadaCompleta(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        main.ARQ_SITE = self.tmp / "site" / "ofertas.json"
        main.ARQ_HIST = self.tmp / "dados" / "historico.json"
        main.ARQ_POST = self.tmp / "dados" / "postados.json"
        main.ARQ_SITE.parent.mkdir(parents=True)
        agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        main.gravar(main.ARQ_SITE, {"ofertas": [
            {"id": "ex1", "titulo": "Exemplo", "exemplo": True, "origem": "", "adicionado": agora},
            {"id": "m1", "titulo": "Manual ML", "nicho": "casa", "loja": "Mercado Livre", "preco": 50,
             "preco_antigo": 80, "link": "https://mercadolivre.com/sec/abc", "origem": "manual", "adicionado": agora},
        ]})
        self.fix = self.tmp / "fix.json"
        self.fix.write_text(json.dumps({
            "air fryer": [no(1, "Air fryer 4L", 250, 40), no(2, "Air fryer ruim", 250, 40, nota=3.9)],
            "perfume feminino": [no(3, "Perfume floral 100ml", 120, 35)],
            "fone bluetooth": [no(4, "Fone bluetooth ANC", 180, 30, com="0.05")],
            "tênis feminino": [no(5, "Tênis casual", 150, 10)],
        }), encoding="utf-8")

    def test_rodada(self):
        main.ARQ_VIDEOS = self.tmp / "dados" / "videos.json"
        main.PASTA_VIDEOS = self.tmp / "videos"
        main.PASTA_PRONTOS = self.tmp / "prontos"
        codigo = main.rodar(Namespace(simulado=str(self.fix), sem_telegram=True, sem_videos=False))
        self.assertEqual(codigo, 0)
        site = json.loads(main.ARQ_SITE.read_text(encoding="utf-8"))
        ids = [o["id"] for o in site["ofertas"]]
        self.assertIn("m1", ids)                   # manual preservada
        self.assertNotIn("ex1", ids)               # exemplo removido
        self.assertIn("shopee-1", ids)
        self.assertNotIn("shopee-2", ids)          # nota baixa
        self.assertNotIn("shopee-5", ids)          # desconto pequeno
        auto = [o for o in site["ofertas"] if o["origem"] == "auto"]
        self.assertTrue(all(o["link"].startswith("https://") for o in auto))
        self.assertTrue(set(auto[0]) <= set(main.CAMPOS_SITE))
        hist = json.loads(main.ARQ_HIST.read_text(encoding="utf-8"))
        self.assertIn("shopee-1", hist)
        if shutil.which("ffmpeg"):
            vids = json.loads(main.ARQ_VIDEOS.read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(vids), 1)
            self.assertLessEqual(len(vids), main.config.MAX_VIDEOS_POR_RODADA)
            self.assertEqual(len(list(main.PASTA_PRONTOS.glob("*.mp4"))), len(vids))
            self.assertEqual(len(list(main.PASTA_PRONTOS.glob("*.txt"))), len(vids))


def _tem_pyworld():
    try:
        import pyworld  # noqa: F401
        return True
    except ImportError:
        return False


@unittest.skipUnless(shutil.which("ffmpeg") and _tem_pyworld(), "ffmpeg/pyworld ausentes")
class TestCoro(unittest.TestCase):
    def _fala_sintetica(self):
        """Três 'vogais' com tom, separadas por ruído (consoantes surdas)."""
        import numpy as np
        sr, rng = 44100, np.random.default_rng(0)
        partes = []
        for f, dur in ((140, 0.18), (150, 0.2), (130, 0.3)):
            t = np.arange(int(sr * dur)) / sr
            v = sum(np.sin(2 * np.pi * f * h * t) / h for h in range(1, 12)) * np.hanning(len(t))
            partes += [rng.normal(0, 0.02, int(sr * 0.06)), v * 0.3]
        return np.concatenate(partes), sr

    def test_silabas_e_coro(self):
        import numpy as np
        import pyworld as pw
        import coro
        x, sr = self._fala_sintetica()
        f0, t = pw.harvest(x, sr, frame_period=coro.FP, f0_floor=60, f0_ceil=600)
        sp = pw.cheaptrick(x, f0, t, sr)
        sil = coro.silabas(f0, np.log(sp.sum(1) + 1e-12))
        self.assertEqual(len(sil), 3)
        self.assertTrue(all(a < b for a, b in sil))
        pasta = Path(tempfile.mkdtemp())
        fala = pasta / "fala.wav"
        coro.gravar_wav(fala, np.stack([x, x], axis=1), sr)
        saida = coro.gerar(pasta / "abertura.wav", fala)
        d = video_duracao(saida)
        self.assertTrue(2.5 < d < 4.5, d)


def video_duracao(arq):
    import video
    return video.duracao(arq)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg ausente")
class TestVideo(unittest.TestCase):
    def test_video_com_foto_sem_voz(self):
        import video
        from PIL import Image
        video.baixar_foto = lambda url: Image.new("RGBA", (800, 600), (40, 120, 200, 255))
        o = {"id": "shopee-9", "titulo": "Air fryer 4L antiaderente com cesto removível e timer digital",
             "nicho": "casa", "loja": "Shopee", "preco": 249.0, "preco_antigo": 399.0, "imagem": "https://x", "cupom": "OFF10"}
        destino = Path(tempfile.mkdtemp()) / video.nome_arquivo(o)
        video.montar(o, destino, com_voz=False)
        self.assertTrue(destino.exists() and destino.stat().st_size > 50_000)
        self.assertGreater(video.duracao(destino), 9)
        self.assertEqual(video.roteiro(o)[0], "Descontou!")
        self.assertIn("38 por cento", video.roteiro(o)[2])

    def test_legenda_post(self):
        o = {"titulo": "Fone X", "preco": 50, "preco_antigo": 100, "loja": "Shopee", "nicho": "tech"}
        t = main.legenda_post(o)
        self.assertIn("(-50%)", t)
        self.assertIn("#publi", t)


if __name__ == "__main__":
    unittest.main()
