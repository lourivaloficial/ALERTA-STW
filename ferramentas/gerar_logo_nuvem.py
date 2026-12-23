"""Gera a logo do globo do Radar STW feita de nuvem (docs/alertas/img/logo-globo-nuvem.webp).
Parte da logo branca (logo-globo.webp): deforma o contorno com ruido, estufa em "bolas" de nuvem e pinta com luz e sombra.
Rodar: python ferramentas/gerar_logo_nuvem.py   (precisa de numpy e scipy, so no PC)"""
import os
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

AQUI = os.path.dirname(os.path.abspath(__file__))
PASTA = os.path.join(AQUI, "..", "docs", "alertas", "img")
rng = np.random.default_rng(7)


def ruido(n, s):
    r = gaussian_filter(rng.standard_normal((n, n)), s, mode="wrap")
    return r / r.std()


def liso(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def main():
    logo = Image.open(os.path.join(PASTA, "logo-globo.webp")).convert("RGBA")
    n = logo.size[0]
    A = np.asarray(logo.getchannel("A"), dtype=np.float32) / 255
    A = np.clip(gaussian_filter(A, 1.8) * 1.9, 0, 1)            # engrossa um pouco: nuvem e mais cheia que o tracado
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    # contorno torto, como nuvem
    dx = (ruido(n, 26) * 0.7 + ruido(n, 12) * 0.3) * 4
    dy = (ruido(n, 26) * 0.7 + ruido(n, 12) * 0.3) * 4
    Aw = map_coordinates(A, [yy + dy, xx + dx], order=1, mode="nearest")
    B = gaussian_filter(Aw, 5)
    # bolas de nuvem (couve-flor): ruido dobrado em varias escalas
    p = np.zeros((n, n), np.float32)
    for s, w in ((14, .45), (7, .35), (4, .20)):
        p += w * (1 - np.clip(np.abs(ruido(n, s)) / 2.4, 0, 1))
    F = B + 0.17 * (p - 0.55)
    massa = liso(F, 0.30, 0.46)
    # altura -> luz
    H = gaussian_filter(massa, 6) * 0.45 + gaussian_filter(massa, 18) * 0.55 + 0.22 * gaussian_filter(p, 2.5) * massa
    gy, gx = np.gradient(gaussian_filter(H, 1.2))
    k = 5.0
    nx, ny, nz = -gx * k, -gy * k, np.ones_like(H)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / ln, ny / ln, nz / ln
    L = np.array([-0.45, -0.55, 0.70]); L /= np.linalg.norm(L)
    lit = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
    lit = liso(lit, 0.55, 1.0)
    grosso = gaussian_filter(massa, 14)                       # miolo da nuvem: mais claro; beirada: mais fina e lilas
    t = np.clip(lit * 0.55 + 0.55 * grosso + 0.22 * (p - 0.5), 0, 1)
    sombra = np.array([150, 134, 240], np.float32)
    meio = np.array([216, 208, 255], np.float32)
    luz = np.array([255, 253, 255], np.float32)
    t3 = t[..., None]
    cor = np.where(t3 < 0.5, sombra + (meio - sombra) * (t3 / 0.5), meio + (luz - meio) * ((t3 - 0.5) / 0.5))
    # fiapos leves em volta (nuvem solta)
    fiapo = 0.30 * liso(F, 0.10, 0.28) * liso(p, 0.50, 0.72)
    halo = 0.30 * liso(gaussian_filter(massa, 9), 0.05, 0.5)      # nevoa macia em volta
    alfa = np.clip(np.maximum(np.maximum(massa, fiapo), halo), 0, 1)
    out = np.dstack([cor, alfa * 255]).clip(0, 255).astype(np.uint8)
    img = Image.fromarray(out, "RGBA")
    img.save(os.path.join(PASTA, "logo-globo-nuvem.webp"), quality=90, method=6)
    prev = Image.new("RGBA", img.size, (60, 40, 190, 255)); prev.alpha_composite(img)
    prev.convert("RGB").save(os.path.join(os.environ.get("TEMP", "."), "logo_nuvem_prev.png"))
    print("ok", os.path.getsize(os.path.join(PASTA, "logo-globo-nuvem.webp")) // 1024, "KB")


if __name__ == "__main__":
    main()
