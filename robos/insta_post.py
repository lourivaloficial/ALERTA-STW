"""Imagem original com a logo e o "Apoie-um-criador" clarinho, e a legenda para o dono postar no Instagram e Threads o que foi publicado pelo privado.
Nunca leva venda de V-Bucks (regra do projeto).
"""
import colorsys, io, os, re
from PIL import Image, ImageDraw, ImageFilter, ImageOps
import marca
import noticias

W, H = 1080, 1350
AUMENTO = 1.2               # quanto a arte larga cresce (perde ate ~8% de cada lado)
SOBRA_MIN = 300             # altura minima fora da imagem, para a logo e a caixa
VENDA = re.compile(r"lorivasvb|r\$ ?\d|\bvendo\b|\bvendemos\b|chame no privado", re.I)


def partes(legenda):
    """(titulo, texto) da legenda do Telegram, sem emoji e sem a linha do codigo."""
    linhas = ["".join(c for c in l if ord(c) < 0x2600).strip() for l in legenda.split("\n")]
    linhas = [l for l in linhas if l and "Use o código" not in l]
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
    tela = tela.convert("RGBA").resize((largura, round(tela.height * largura / tela.width)), Image.LANCZOS)
    m = Image.new("L", tela.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, tela.width - 1, tela.height - 1], largura // 32, fill=225)
    tela.putalpha(m)
    ImageDraw.Draw(tela).rounded_rectangle([0, 0, tela.width - 1, tela.height - 1], largura // 32,
                                           outline=tom(forca * 0.45, 1) + (230,), width=2)
    return tela.rotate(-3, expand=True, resample=Image.BICUBIC)


def arte(jpg):
    """Formato 1080x1350 sem tampar nada: a imagem original entra inteira e a logo e o apoie-um-criador ficam
    fora dela, sobre um fundo desfocado da propria imagem."""
    original = Image.open(io.BytesIO(jpg)).convert("RGBA")
    foto = ImageOps.contain(original, (W, H - SOBRA_MIN), Image.LANCZOS)
    if foto.height < 760:                          # arte larga: aumenta, cortando um pouco dos lados
        foto = ImageOps.fit(original, (W, min(760, round(foto.height * AUMENTO))), Image.LANCZOS)
    im = ImageOps.fit(original, (W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(40))
    im = Image.blend(im, Image.new("RGBA", im.size, (0, 0, 0, 255)), 0.45)
    cor = cor_da_arte(original)
    sobra = H - foto.height
    em_tres = sobra >= 540                          # arte larga: logo em cima, imagem no meio, caixa embaixo
    topo = min(250, sobra - 380) if em_tres else 0
    marca.sombra_de(im, foto, (W - foto.width) // 2, topo, 0.6, 24, 0)
    im.alpha_composite(foto, ((W - foto.width) // 2, topo))
    base, livre = topo + foto.height, sobra - topo  # onde comeca e quanto sobra embaixo
    selo = apoie(410 if em_tres else min(440, int((livre - 40) * 1.6)), cor)
    logo = marca.logo(340, min(190, topo - 40)) if em_tres else marca.logo(400, livre - 60)
    if em_tres:
        onde_logo = ((W - logo.width) // 2, (topo - logo.height) // 2)
        onde_selo = ((W - selo.width) // 2, base + (livre - selo.height) // 2)
    else:                                           # arte alta: logo e caixa lado a lado embaixo
        onde_logo = ((W - selo.width - logo.width) // 3, base + (livre - logo.height) // 2)
        onde_selo = (W - selo.width - onde_logo[0], base + (livre - selo.height) // 2)
    marca.sombra_de(im, logo, *onde_logo)
    im.alpha_composite(logo, onde_logo)
    marca.sombra_de(im, selo, *onde_selo, 0.55, 18, 12)
    im.alpha_composite(selo, onde_selo)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=95)
    return buf.getvalue()


def legenda(titulo, texto):
    return "\n\n".join(p for p in (titulo, texto, "Use o código de criador: lorivas",
                                  "#fortnite #fortnitebr #EpicPartner") if p)
