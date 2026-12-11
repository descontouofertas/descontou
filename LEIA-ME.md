# Descontou Ofertas — guia de lançamento

Tudo o que é código já está pronto. Faltam só as etapas que precisam do seu CPF, do seu celular ou do seu login. Siga na ordem; cada uma leva poucos minutos (fora a espera da aprovação da Shopee).

## O que tem nesta pasta

| Pasta / arquivo | Para que serve |
|---|---|
| `site/index.html` | O site "link na bio" com as ofertas |
| `site/admin.html` | Seu painel: adicionar ofertas, gerar legenda e imagens de post/story |
| `site/ofertas.json` | As ofertas que aparecem no site (o motor atualiza sozinho) |
| `motor/` | O robô que busca as promoções na Shopee, confere se a queda de preço é real e posta no Telegram |
| `dados/` | Histórico de preços (o motor usa para pegar desconto falso) |
| `.github/workflows/motor.yml` | Faz o motor rodar sozinho a cada 30 minutos, de graça, e publica o site |

## Etapa 1 — Inscrição nos programas de afiliados (comece hoje)

1. **Shopee:** entre em affiliate.shopee.com.br e se inscreva. A aprovação é manual e leva alguns dias.
   Depois de aprovado, abra a seção **Open API** do painel de afiliado e anote o **App ID** e o **App Secret**.
2. **Mercado Livre:** entre em mercadolivre.com.br/l/afiliados-home e se inscreva com uma conta de **comprador** (não pode ser conta de vendedor). Conecte o Instagram @descontouofertas__.
3. Tenha em mãos CPF e conta bancária brasileira: os programas pedem para pagar as comissões.

## Etapa 2 — Colocar o site no ar (GitHub, grátis)

1. Crie uma conta em github.com.
2. Clique em **New repository** → nome `descontou` → marque **Public** → **Create repository**.
   (O repositório pode ser público: as senhas ficam guardadas à parte, em "Secrets", e ninguém vê.)
3. Na página do repositório, clique em **uploading an existing file** e arraste **todo o conteúdo desta pasta** (incluindo a pasta `.github`). Clique em **Commit changes**.
   Se a pasta `.github` não for enviada (no Mac ela fica oculta: aperte Cmd+Shift+. para mostrar), crie o arquivo pelo botão **Add file › Create new file** com o nome `.github/workflows/motor.yml` e cole o conteúdo do arquivo.
4. Vá em **Settings › Pages** → em **Source** escolha **GitHub Actions**.
5. Vá na aba **Actions** → clique em **Motor de ofertas** → **Run workflow**.
   Em 1 a 2 minutos o site estará em `https://descontouofertas.com.br` (o endereço antigo descontouofertas.github.io/descontou redireciona para ele).
6. Coloque esse link na bio do Instagram.
   (Domínio descontouofertas.com.br registrado na Hostinger em 11/12/2026 — renovação em 11/12/2027.)

## Etapa 3 — Ligar a Shopee no motor (quando a Shopee aprovar)

1. No repositório: **Settings › Secrets and variables › Actions › New repository secret**.
2. Crie dois segredos:
   - `SHOPEE_APP_ID` = seu App ID
   - `SHOPEE_SECRET` = seu App Secret
3. Rode o workflow de novo (Actions › Motor de ofertas › Run workflow). A partir daí, a cada 30 minutos o site recebe as melhores ofertas da Shopee, já com o seu link de afiliado.

## Etapa 4 — Telegram (por último)

1. No app do Telegram: **Novo canal** → nome `Descontou Ofertas` → público → link `descontou_ofertas`.
2. Fale com **@BotFather** → `/newbot` → escolha um nome (ex.: Descontou Bot) → ele te dá um **token**.
3. No canal, vá em **Administradores › Adicionar administrador** e adicione o seu bot com permissão para publicar.
4. No GitHub, crie mais dois segredos:
   - `TELEGRAM_BOT_TOKEN` = o token do BotFather
   - `TELEGRAM_CHAT_ID` = `@descontou_ofertas`
5. No arquivo `site/index.html`, procure `telegram: ""` e coloque `telegram: "https://t.me/descontou_ofertas"` (ou me peça que eu faço).

O motor posta no máximo 4 ofertas novas por hora, alternando os nichos, para o canal não virar spam.

## Vídeos automáticos (Reels, Shorts, TikTok)

A cada rodada, o motor cria um vídeo vertical de cerca de 10 segundos para as **2 melhores ofertas novas** (até 2 por rodada). Ofertas de exemplo não ganham vídeo.
- 4 cenas: gancho "DESCONTOU!" com o % OFF → foto e nome do produto → preço "de / por" → "Link na bio".
- Narração com voz brasileira natural (Francisca), em ritmo calmo. Não tem música de fundo, para evitar problemas de direitos autorais (dá para pôr um som em alta direto no app ao postar).
- **Onde pegar os vídeos:** no GitHub, abra **Actions**, clique na rodada e, em **Artifacts**, baixe **videos-reels-shorts**. Os vídeos ficam guardados por 7 dias.
- **Mais prático:** crie o secret `TELEGRAM_ADMIN_CHAT_ID` com o número do seu chat privado com o bot. Cada vídeo chega no seu Telegram com a legenda pronta para copiar (com #publi).
- Para gerar à mão: `python motor/video.py --id <id-da-oferta>`.

## Como as ofertas são escolhidas

- Busca dezenas de palavras-chave em Casa, Beleza, Moda e Tech (lista em `motor/config.py`).
- Filtros: desconto de 25% ou mais, nota 4,6+, 100+ vendas, comissão de 3%+, preço entre R$ 15 e R$ 3.000.
- **Detector de desconto falso:** o motor guarda o preço de cada produto por 30 dias. Se o "desconto" não está abaixo do preço normal, a oferta perde pontos ou é descartada.
- Pontuação = comissão em reais × força da promoção × prova social (vendas e nota).
- Cota por nicho: 35% casa, 25% beleza, 20% moda, 20% tech.

## Ofertas do Mercado Livre e Amazon

Essas lojas não têm uma API pública para gerar link de afiliado automaticamente. Por isso o fluxo é:
1. Gere o link no painel de afiliados da loja.
2. Abra `seu-site/admin.html`, clique em **Recarregar do site**, adicione a oferta e clique em **Baixar ofertas.json**.
3. No GitHub, entre na pasta `site` → **Add file › Upload files** → envie o arquivo. O site se atualiza sozinho e a oferta vai para o Telegram.

No painel você também gera a **legenda pronta** e as **imagens de post (1080×1350) e story (1080×1920)** de cada oferta.

## Se algo der errado

- Aba **Actions** do GitHub: cada rodada mostra um resumo (ex.: `buscas 43/43 | aprovadas 18 | no site 40 | telegram 4`).
- Se a Shopee recusar as credenciais, o site **não é apagado**: ele fica como estava até a próxima rodada boa.
