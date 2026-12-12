"""Publica UM vídeo avulso no canal @descontouofertas (mesmas regras do youtube.py).

Uso: python motor/youtube_um.py exemplos/short-hook-15s.mp4
O título e a descrição vêm do .txt com o mesmo nome (título, linha "---", descrição).
"""
import json
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import youtube as Y  # noqa: E402


def main() -> int:
    arq = Path(sys.argv[1])
    txt = arq.with_suffix(".txt").read_text(encoding="utf-8")
    titulo, _, desc = txt.partition("\n---\n")
    titulo, desc = titulo.strip()[:100], desc.strip().replace("https://descontouofertas.com.br", Y.SITE_YT)
    estado = Y.ler(Y.ARQ_ESTADO, {"enviados": {}, "contador": 0, "promo_idx": 0})
    chave = f"avulso:{arq.name}"
    if chave in estado.get("enviados", {}):
        print(f"[youtube] já publicado: {estado['enviados'][chave]}")
        return 0
    try:
        acesso = Y.token()
        canal = Y.canal_autorizado(acesso)
        if canal != Y.CANAL:
            print(f"[youtube] BLOQUEADO: autorização do canal {canal or '(nenhum)'}, não do @descontouofertas")
            return 1
        vid = Y.enviar(acesso, arq, titulo, desc)
    except urllib.error.HTTPError as e:
        print(f"[youtube] erro {e.code}: {e.read().decode('utf-8', 'ignore')[:500]}")
        return 1
    estado.setdefault("enviados", {})[chave] = {"quando": Y.agora(), "video": vid, "arquivo": arq.name, "tipo": "avulso"}
    Y.ARQ_ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[youtube] publicado: https://youtube.com/shorts/{vid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
