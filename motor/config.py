"""Configuração do motor de ofertas Descontou.

Ajuste aqui as palavras de busca, os filtros de qualidade e a quantidade de posts.
"""

# Palavras buscadas na Shopee para cada nicho (o motor procura cada uma a cada rodada).
BUSCAS = {
    "casa": [
        "air fryer", "jogo de lençol casal", "organizador de armário", "jogo de panelas",
        "aspirador de pó", "jogo de toalhas", "cafeteira", "liquidificador", "mop giratório",
        "edredom casal", "potes herméticos", "luminária led",
    ],
    "beleza": [
        "perfume feminino", "perfume masculino", "sérum facial", "protetor solar facial",
        "kit cronograma capilar", "secador de cabelo", "prancha alisadora", "base maquiagem",
        "hidratante corporal", "escova secadora", "máscara capilar", "kit skincare",
    ],
    "moda": [
        "tênis feminino", "tênis masculino", "bolsa feminina", "relógio masculino",
        "óculos de sol", "vestido", "camiseta básica", "mochila", "sandália feminina",
    ],
    "tech": [
        "fone bluetooth", "smartwatch", "carregador turbo", "power bank", "caixa de som bluetooth",
        "mouse sem fio", "ssd", "teclado mecânico", "suporte celular", "câmera wifi",
    ],
}

# Participação de cada nicho nas ofertas publicadas (soma = 1.0).
PESO_NICHO = {"casa": 0.35, "beleza": 0.25, "moda": 0.20, "tech": 0.20}

# Filtros de qualidade: só passa oferta boa de verdade.
FILTROS = {
    "desconto_min": 25,        # % mínimo de desconto anunciado
    "queda_real_min": 10,      # % abaixo da mediana dos últimos 30 dias para "queda confirmada"
    "nota_min": 4.6,           # avaliação mínima (0 a 5)
    "vendas_min": 100,         # vendas mínimas do produto
    "comissao_min": 0.03,      # comissão mínima (3%)
    "preco_min": 15.0,         # ignora itens muito baratos (comissão irrisória)
    "preco_max": 3000.0,       # ignora itens caros demais para compra por impulso
}

MAX_OFERTAS_SITE = 40            # ofertas automáticas mantidas no site
MAX_VIDEOS_POR_RODADA = 4        # Reels/Shorts gerados por rodada (as melhores ofertas novas)
MAX_POSTS_POR_RODADA = 4         # ofertas novas enviadas ao Telegram por rodada
DIAS_VALIDADE = 3                # oferta automática sai do site depois disso, se não for revalidada
DIAS_HISTORICO = 30              # janela de histórico de preços
RESULTADOS_POR_BUSCA = 30        # itens pedidos à Shopee por palavra-chave

SHOPEE_ENDPOINT = "https://open-api.affiliate.shopee.com.br/graphql"

SITE_URL = "https://descontouofertas.com.br"   # troque pelo endereço real do site
INSTAGRAM = "@descontouofertas__"
