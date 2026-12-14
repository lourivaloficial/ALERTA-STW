"""Faixa embaixo das fotos publicadas no grupo pelo privado, em tres estilos que se revezam, na cor da arte.
A imagem fica inteira: a faixa entra depois dela. Para o Instagram a faixa e cortada de volta (tirar).
"""
import colorsys, io, os
from PIL import Image, ImageDraw, ImageFont, ImageOps
import insta_post
import marca
import noticias

W, B = 1280, 190             # largura do post e altura da faixa
ESTILOS = 3


def _anton(tam):
    return ImageFont.truetype(os.path.join(marca.PASTA, "Anton-Regular.ttf"), tam)


def _inclina(c, k=0.16):
    return c.transform((c.width + int(k * c.height), c.height), Image.AFFINE, (1, k, -k * c.height, 0, 1, 0),
                       Image.BICUBIC)


def _letras(texto, fonte, de, ate):
    r = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), texto, font=fonte)
    m = Image.new("L", (r[2] - r[0] + 8, r[3] - r[1] + 8))
    ImageDraw.Draw(m).text((4 - r[0], 4 - r[1]), texto, font=fonte, fill=255)
    g = ImageOps.colorize(Image.linear_gradient("L").resize(m.size), de, ate).convert("RGBA")
    g.putalpha(m)
    return g


def _cola(im, figura, x, y):
    marca.sombra_de(im, figura, x, y, 0.7, 6, 5)
    im.alpha_composite(figura, (x, y))


def fazer(jpg, estilo):
    art = Image.open(io.BytesIO(jpg)).convert("RGBA")
    art = art.resize((W, round(art.height * W / art.width)), Image.LANCZOS)
    h, f = insta_post.cor_da_arte(art)
    tom = lambda s, v: tuple(round(c * 255) for c in colorsys.hsv_to_rgb(h, s, v))
    y0 = art.height + 5
    im = Image.new("RGBA", (W, art.height + B), tom(f, 0.3) + (255,))
    luz = Image.radial_gradient("L").resize((900, B * 3)).point(lambda v: max(0, 128 - v) * 255 // 128)
    im.paste(Image.new("RGBA", luz.size, tom(f, 0.75) + (255,)), (640, art.height - B), luz)
    im.paste(art, (0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, art.height, W, y0], fill=tom(f * 0.45, 1))
    logo = marca.logo(330, B - 28)
    _cola(im, logo, 32, y0 + (B - 5 - logo.height) // 2)
    branco = (255, 255, 255)
    estilo %= ESTILOS
    if estilo == 0:                                  # banner
        nome = _inclina(_letras("LORIVAS", _anton(112), branco, tom(f * 0.4, 1)))
        use = _inclina(_letras("USE O CÓDIGO", _anton(46), branco, branco))
        x = 1248 - nome.width
        _cola(im, nome, x, y0 + B - 5 - nome.height - 12)
        _cola(im, use, x - use.width - 18, y0 + (B - 5 - use.height) // 2)
    elif estilo == 1:                                # apoie-um-criador
        t = Image.open(os.path.join(marca.PASTA, "apoio", "tela.png")).convert("L")
        t = t.crop((30, 36, 520, 86))
        titulo = Image.new("RGBA", t.size, (255, 255, 255, 0))
        titulo.putalpha(t.point(lambda v: max(0, min(255, (v - 70) * 2))))
        _cola(im, titulo, 744, y0 + 22)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([752, y0 + 86, 1246, y0 + 162], 20, fill=tom(f, 0.55), outline=tom(f * 0.45, 1), width=3)
        d.text((782, y0 + 124), "LORIVAS", font=noticias.fonte("SemiBold", 46), fill="white", anchor="lm")
        d.rounded_rectangle([1112, y0 + 96, 1236, y0 + 152], 14, fill=branco)
        d.text((1174, y0 + 125), "OK", font=noticias.fonte("SemiBold", 34), fill=tom(f, 0.35), anchor="mm")
    else:                                            # faixa amarela
        placa = Image.new("RGBA", (520, 118), marca.DESTAQUE + (255,))
        nome = _letras("LORIVAS", _anton(82), tom(f, 0.3), tom(f, 0.3))
        placa.alpha_composite(nome, ((520 - nome.width) // 2, (118 - nome.height) // 2))
        placa = _inclina(placa)
        _cola(im, placa, 1248 - placa.width, y0 + 56)
        _cola(im, _inclina(_letras("USE O CÓDIGO", _anton(36), branco, branco)), 1282 - placa.width, y0 + 8)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=95, subsampling=0)
    return buf.getvalue()


def tirar(jpg):
    """Devolve a arte sem a faixa (ela tem altura fixa em relacao a largura, mesmo se o Telegram reduziu)."""
    im = Image.open(io.BytesIO(jpg)).convert("RGB")
    buf = io.BytesIO()
    im.crop((0, 0, im.width, im.height - round(im.width * B / W))).save(buf, "JPEG", quality=95, subsampling=0)
    return buf.getvalue()
