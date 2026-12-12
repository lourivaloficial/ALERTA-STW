"""Cores e logo da marca Lorivas (azul e branco), usadas por todos os robos."""
import os
from PIL import Image, ImageOps

PASTA = os.path.dirname(os.path.abspath(__file__))

AZUL_CLARO = (0, 178, 250)     # meio do fundo
AZUL = (0, 62, 216)            # bordas do fundo
MARINHO = (0, 28, 100)         # contorno das letras e texto sobre branco
CARTAO = (0, 38, 134)          # quadros escuros
CARTAO_CLARO = (0, 50, 165)    # linhas dos alertas
BRANCO = (255, 255, 255)
GELO = (222, 239, 255)         # texto secundario
APAGADO = (165, 200, 245)      # preco riscado, fonte da materia
CIANO = (130, 235, 255)        # V-Bucks e classe (o azul antigo sumiria no fundo)
DESTAQUE = (255, 200, 40)      # amarelo de sempre


def fundo(largura, altura):
    """Degrade radial da foto do grupo: claro no meio, escuro nas bordas."""
    g = Image.radial_gradient("L").resize((largura, altura), Image.BICUBIC)
    return ImageOps.colorize(g, AZUL_CLARO, AZUL).convert("RGBA")


def logo(largura, altura):
    """logo.png (branca, fundo transparente) no maior tamanho que couber na caixa."""
    try:
        lg = Image.open(os.path.join(PASTA, "logo.png")).convert("RGBA")
    except Exception:
        return None
    return ImageOps.contain(lg, (largura, altura), Image.LANCZOS)


def mascote(nome, largura, altura):
    """Loribo pronto (pasta mascotes/, criada por mascote.py) no maior tamanho que couber na caixa."""
    try:
        m = Image.open(os.path.join(PASTA, "mascotes", nome + ".png")).convert("RGBA")
    except Exception:
        return None
    return ImageOps.contain(m, (largura, altura), Image.LANCZOS)


def borda(tam):
    """Contorno azul-marinho proporcional ao tamanho da letra (usar como **borda(tam))."""
    return {"stroke_width": max(1, round(tam * 0.07)), "stroke_fill": MARINHO}
