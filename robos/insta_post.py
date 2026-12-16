"""Imagem original com a logo e o "Apoie-um-criador" clarinho, e a legenda para o dono postar no Instagram e Threads o que foi publicado pelo privado.
Nunca leva venda de V-Bucks (regra do projeto).
"""
import colorsys, io, os, re
from PIL import Image, ImageDraw, ImageFilter, ImageOps
import marca
import noticias
from discord_noticias import PEDE_APOIO

W, H = 2160, 2700              # o dobro do Instagram, para as letras ficarem nitidas
AUMENTO = 1.2               # quanto a arte larga cresce (perde ate ~8% de cada lado)
SOBRA_MIN = 600             # altura minima fora da imagem, para a logo e a caixa
# preco de jogo, passe ou item da loja e noticia e pode; barra so a venda do dono e V-Bucks por dinheiro
VENDA = re.compile(r"lorivasvb|\bvendo\b|\bvendemos\b|chame no privado"
                   r"|v-?bucks[^.!?\n]{0,60}?r\$ ?\d|r\$ ?\d[\d.,]*[^.!?\n]{0,60}?v-?bucks", re.I)


def partes(legenda):
    """(titulo, texto) da legenda do Telegram, sem emoji e sem a linha do codigo."""
    linhas = ["".join(c for c in l if ord(c) < 0x2600).strip() for l in legenda.split("\n")]
    linhas = [l for l in linhas if l and not l.startswith("Use o código lorivas ao comprar")]
    return (linhas[0] if linhas else "Novidade no Fortnite"), "\n".join(linhas[1:])


def cor_da_arte(im):
    """A cor que manda na imagem (o tom mais forte), como (matiz de 0 a 1, forca da cor)."""
    pontos = im.convert("RGB").resize((80, 80)).getdata()
    pesos, total = [0.0] * 24, 0.0
    for r, g, b in pontos:
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        pesos[int(h * 24) % 24] += s * s * v
        total += s * s * v
    if total / len(pontos) < 0.03:                    # imagem quase sem cor: caixa acinzentada
        return 0.6, 0.15
    viz = [pesos[i - 1] + 2 * pesos[i] + pesos[(i + 1) % 24] for i in range(24)]
    return (viz.index(max(viz)) + 0.5) / 24, 0.82


def apoie(largura, cor):
    """A caixa "Apoie-um-criador" do jogo (arte/apoio/tela.png) na cor da propria imagem, meio transparente e
    levemente inclinada, para combinar com qualquer arte."""
    matiz, forca = cor
    tom = lambda s, v: tuple(round(c * 255) for c in colorsys.hsv_to_rgb(matiz, s, v))
    tela = Image.open(os.path.join(marca.PASTA, "apoio", "tela.png")).convert("L")
    tela = ImageOps.colorize(tela, black=(0, 0, 0), white=(255, 255, 255), mid=tom(forca, 0.45), midpoint=80)
    # monta a caixa no triplo do tamanho e so reduz no fim: borda lisa e letras nitidas, sem serrilhado
    grande = largura * 3
    tela = tela.convert("RGBA").resize((grande, round(tela.height * grande / tela.width)), Image.LANCZOS)
    m = Image.new("L", tela.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, tela.width - 1, tela.height - 1], grande // 32, fill=235)
    tela.putalpha(m)
    ImageDraw.Draw(tela).rounded_rectangle([0, 0, tela.width - 1, tela.height - 1], grande // 32,
                                           outline=tom(forca * 0.45, 1) + (235,), width=grande // 180)
    tela = tela.rotate(-3, expand=True, resample=Image.BICUBIC)
    return tela.resize((tela.width // 3, tela.height // 3), Image.LANCZOS)


def arte(jpg):
    """Formato 1080x1350 sem tampar nada: a imagem original entra inteira e a logo e o apoie-um-criador ficam
    fora dela, sobre um fundo desfocado da propria imagem."""
    original = Image.open(io.BytesIO(jpg)).convert("RGBA")
    foto = ImageOps.contain(original, (W, H - SOBRA_MIN), Image.LANCZOS)
    if foto.height < 1520:                         # arte larga: aumenta, cortando um pouco dos lados
        foto = ImageOps.fit(original, (W, min(1520, round(foto.height * AUMENTO))), Image.LANCZOS)
    im = ImageOps.fit(original, (W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(80))
    im = Image.blend(im, Image.new("RGBA", im.size, (0, 0, 0, 255)), 0.45)
    cor = cor_da_arte(original)
    sobra = H - foto.height
    em_tres = sobra >= 1080                         # arte larga: logo em cima, imagem no meio, caixa embaixo
    topo = min(500, sobra - 760) if em_tres else 0
    marca.sombra_de(im, foto, (W - foto.width) // 2, topo, 0.6, 48, 0)
    im.alpha_composite(foto, ((W - foto.width) // 2, topo))
    base, livre = topo + foto.height, sobra - topo  # onde comeca e quanto sobra embaixo
    selo = apoie(820 if em_tres else min(880, int((livre - 80) * 1.6)), cor)
    logo = marca.logo(680, min(380, topo - 80)) if em_tres else marca.logo(800, livre - 120)
    if em_tres:
        onde_logo = ((W - logo.width) // 2, (topo - logo.height) // 2)
        onde_selo = ((W - selo.width) // 2, base + (livre - selo.height) // 2)
    else:                                           # arte alta: logo e caixa lado a lado embaixo
        onde_logo = ((W - selo.width - logo.width) // 3, base + (livre - logo.height) // 2)
        onde_selo = (W - selo.width - onde_logo[0], base + (livre - selo.height) // 2)
    marca.sombra_de(im, logo, *onde_logo, desfoque=24, desce=20)
    im.alpha_composite(logo, onde_logo)
    marca.sombra_de(im, selo, *onde_selo, 0.55, 36, 24)
    im.alpha_composite(selo, onde_selo)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=95, subsampling=0)     # sem borrar as letras coloridas
    return buf.getvalue()


def legenda(titulo, texto):
    codigo = "" if PEDE_APOIO.search(f"{titulo}\n{texto}") else "Use o código de criador: lorivas"
    return "\n\n".join(p for p in (titulo, texto, codigo,
                                  "#fortnite #fortnitebr #EpicPartner") if p)
