"""Poe no Radar o QR Code e o Pix copia e cola do apoio, a partir da chave aleatoria, um por valor sugerido
e um sem valor (quem paga digita no banco).
Troca a linha "var PIX=" de docs/alertas/index.html; depois rodar ferramentas/paginas_site.py (copia para /diarias/ e /loja/).

Uso (no PC, precisa de: pip install segno): python ferramentas/gerar_pix.py <chave-aleatoria> [index.html]
A chave fica publica no site (e assim que o Pix funciona); aceita so chave aleatoria, nunca CPF, telefone ou e-mail."""
import json, os, re, sys

VALORES = (5, 10, 20, 0)               # 0 = outro valor
NOME, CIDADE = "RADAR STW", "BRASIL"      # obrigatorios no codigo; quem paga ve no banco o nome do dono da chave


def campo(ident, valor):
    return f"{ident}{len(valor):02d}{valor}"


def crc16(texto):
    """CRC-16/CCITT-FALSE, o que o Banco Central pede no campo 63."""
    c = 0xFFFF
    for b in texto.encode("ascii"):
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return f"{c:04X}"


def codigo(chave, valor=0):
    chave = chave.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", chave):
        raise SystemExit("Isto nao e uma chave aleatoria do Pix (formato 8-4-4-4-12). Nada foi gravado.")
    x = (campo("00", "01") + campo("26", campo("00", "br.gov.bcb.pix") + campo("01", chave)) + campo("52", "0000")
         + campo("53", "986") + (campo("54", f"{valor:.2f}") if valor else "") + campo("58", "BR") + campo("59", NOME) + campo("60", CIDADE)
         + campo("62", campo("05", "***")) + "6304")
    return x + crc16(x)


def main():
    import segno
    borda, ops = 4, []
    for v in VALORES:
        cod = codigo(sys.argv[1], v)
        # mascara 1: a que mais leitores leram nos testes (02/01/2027)
        m = [list(l) for l in segno.make(cod, error="m", mask=1, micro=False).matrix]
        d = ""
        for y, l in enumerate(m):        # traco horizontal por sequencia de quadradinhos pretos
            x = 0
            while x < len(l):
                n = 0
                while x + n < len(l) and l[x + n]:
                    n += 1
                if n:
                    d += f"M{x + borda} {y + borda}.5h{n}"
                x += n or 1
        ops.append({"v": v, "codigo": cod, "lado": len(m) + 2 * borda, "qr": d})
    arq = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "alertas", "index.html")
    with open(arq, encoding="utf-8", newline="") as f:
        pagina = f.read()
    linha = "var PIX=" + json.dumps(ops, separators=(",", ":")) + ";"
    pagina, n = re.subn(r"^var PIX=[^\r\n]*", lambda _: linha, pagina, flags=re.M)
    if n != 1:
        raise SystemExit(f"Esperava 1 linha 'var PIX=' na pagina, achei {n}. Nada foi gravado.")
    with open(arq, "w", encoding="utf-8", newline="") as f:
        f.write(pagina)
    for o in ops:
        print(o["v"] or "outro valor", o["codigo"])


if __name__ == "__main__":
    main()
