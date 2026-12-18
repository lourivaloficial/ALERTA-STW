import time, json, os, re, sys, uuid, urllib.request, urllib.error
import marca

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
TOPICO = "venda"                  # sala do grupo (numero em topicos.json)

# ====== EDITE AQUI ======
CONTATO_URL = "https://t.me/lorivasvb"
TEXTO_BOTAO = "💬 Comprar / Falar comigo"
APAGAR_ANTERIOR = True                      # apaga a tabela anterior antes de postar a nova
# ========================

IMAGEM = "arte/tabela.png"
ESTADO = "estado/ultima_tabela.txt"

# moeda de V-Bucks girando (emoji animado do Telegram, o mesmo dos alertas)
MOEDA = '<tg-emoji emoji-id="5359530877967670669">💰</tg-emoji>'

LEGENDA = (f"{MOEDA} Tabela de V-Bucks | Lorivas\n"
           "Pix • Entrega rápida • Suporte\n\n"
           "👇 Toque no botão para falar comigo e garantir os seus!")


def abrir(req, timeout=120, tentativas=4):
    """urlopen com novas tentativas quando a rede cai (erro de conexao ou 429/5xx)."""
    erro = None
    for k in range(tentativas):
        try:
            return urllib.request.urlopen(req, timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise
            erro = e
        except Exception as e:
            erro = e
        print(f"falha de rede ({erro}); tentativa {k + 1}/{tentativas}")
        time.sleep(3 * (k + 1))
    raise erro


def api(metodo, dados):
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{metodo}",
                                 data=json.dumps(dados).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.loads(abrir(req, 30).decode())


def enviar_foto(png, legenda, botao_texto, botao_url):
    b = uuid.uuid4().hex
    markup = json.dumps({"inline_keyboard": [[{"text": botao_texto, "url": botao_url}]]})
    corpo = b""
    campos = marca.nos_campos({"chat_id": TELEGRAM_CHAT_ID, **marca.fio(TOPICO, TELEGRAM_CHAT_ID), "caption": legenda, "parse_mode": "HTML", "reply_markup": markup})
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    corpo += (f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="tabela.png"\r\n'
              f'Content-Type: image/png\r\n\r\n').encode() + png + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        return json.loads(abrir(req, 60).decode())
    except urllib.error.HTTPError as e:
        if e.code != 400 or "<tg-emoji" not in legenda:
            raise
        print("Telegram recusou o emoji animado; enviando o comum")
        return enviar_foto(png, re.sub(r"</?tg-emoji[^>]*>", "", legenda), botao_texto, botao_url)


def imagem_do_dia():
    """A tabela nas cores do heroi do dia (o mesmo dos alertas). Se algo falhar, vai a azul salva."""
    try:
        from datetime import datetime, timezone
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
        import alertas, gerar_tabela
        alertas.usar_heroi(datetime.now(timezone.utc).strftime("%d/%m/%y"))     # mesma data usada nos alertas
        if alertas.TEMA["fundo"]:
            return gerar_tabela.gerar(alertas.TEMA)
    except Exception as e:
        print("sem tema do dia:", e)
    return open(IMAGEM, "rb").read()


def main():
    if not CONTATO_URL.startswith("http"):
        print("Falta colocar o seu link em CONTATO_URL no arquivo enviar_tabela.py"); sys.exit(1)
    if not os.path.exists(IMAGEM):
        print("Falta o arquivo tabela.png na raiz do repositorio"); sys.exit(1)
    anterior = None
    if APAGAR_ANTERIOR and os.path.exists(ESTADO):
        anterior = open(ESTADO).read().strip() or None
    imagem = imagem_do_dia()
    try:                                                  # copia no Drive (so Telegram: tem venda, nao vai para o Instagram)
        from datetime import datetime, timezone, timedelta
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
        import entrega
        agora = datetime.now(timezone.utc) + timedelta(hours=-3)
        entrega.guardar(("Lorivas", "Tabela V-Bucks (so Telegram)", f"{agora:%d-%m-%Y}"),
                        [(f"{agora:%Hh%M} - Tabela.jpg", imagem)])
    except Exception as e:
        print("ATENCAO: tabela nao foi para o Drive:", repr(e))
    resp = enviar_foto(imagem, LEGENDA, TEXTO_BOTAO, CONTATO_URL)
    novo_id = resp["result"]["message_id"]
    open(ESTADO, "w").write(str(novo_id))
    print("tabela enviada, message_id", novo_id)
    if anterior:
        try:
            api("deleteMessage", {"chat_id": TELEGRAM_CHAT_ID, "message_id": int(anterior)})
            print("tabela anterior apagada")
        except Exception as e:
            print("nao consegui apagar a anterior (tudo bem):", e)


if __name__ == "__main__":
    main()
