"""Posta um anuncio de parceiro (banner + legenda + botao que abre o Telegram dele).
Pasta do anuncio: arte/parceiros/<nome>/ com banner*.jpg (um por dia, em rodizio), legenda.txt (HTML) e botao.txt (texto|link).
Variaveis: PARCEIRO (nome da pasta), DESTINO = "teste" (privado do dono), "grupo" (grupo todo, fixa) ou "topico", TOPICO (id do topico)."""
import json, os, sys, time, glob, urllib.error, urllib.request, uuid

TOKEN = os.environ["TELEGRAM_TOKEN"]
GRUPO = os.environ["TELEGRAM_CHAT_ID"]
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "robos"))
import marca
from datetime import datetime, timedelta, timezone


def api(metodo, campos, arquivos=()):
    b = uuid.uuid4().hex
    corpo = b""
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for chave, nome, dados in arquivos:
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="{chave}"; filename="{nome}"\r\n'
                  f'Content-Type: application/octet-stream\r\n\r\n').encode() + dados + b"\r\n"
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/{metodo}", data=corpo + f"--{b}--\r\n".encode(),
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    for tentativa in range(3):
        try:
            return json.loads(urllib.request.urlopen(req, timeout=120).read())["result"]
        except urllib.error.HTTPError as e:
            erro = json.loads(e.read() or b"{}")
            print(metodo, "recusado:", e.code, erro.get("description"))      # nao traz token nem id
            if e.code != 429 or tentativa == 2:
                raise
            time.sleep(erro.get("parameters", {}).get("retry_after", 30) + 1)


def main():
    pasta = os.path.join(RAIZ, "arte", "parceiros", os.environ["PARCEIRO"])
    with open(os.path.join(pasta, "legenda.txt"), encoding="utf-8-sig") as f:
        legenda = f.read().strip()
    texto, link = open(os.path.join(pasta, "botao.txt"), encoding="utf-8-sig").read().strip().split("|")
    if not link.startswith("https://t.me/"):
        raise SystemExit("o botao so pode abrir um link t.me")
    banners = sorted(glob.glob(os.path.join(pasta, "banner*.jpg")))            # rodizio: um por dia (horario de Brasilia)
    hoje = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
    with open(banners[hoje.toordinal() % len(banners)], "rb") as f:
        banner = f.read()
    estado = os.path.join(RAIZ, "estado", f"parceria_{os.environ['PARCEIRO']}.json")
    campos = {"parse_mode": "HTML", "caption": legenda,
              "reply_markup": json.dumps({"inline_keyboard": [[{"text": texto, "url": link}]]})}
    destino = os.environ.get("DESTINO", "teste")
    if destino == "grupo":                                 # grupo todo, sem topico; a mensagem e fixada
        campos["chat_id"] = GRUPO
    elif destino == "topico":
        campos.update(chat_id=GRUPO, **marca.fio("parcerias", GRUPO))      # numero em topicos.json
        if os.environ.get("TOPICO", "").isdigit():                          # ou o numero digitado no workflow
            campos["message_thread_id"] = os.environ["TOPICO"]
        if "message_thread_id" not in campos:
            raise SystemExit("faltou o numero do topico (topicos.json: parcerias)")
    else:                                                  # teste: so o dono ve, no privado com o bot
        admins = api("getChatAdministrators", {"chat_id": GRUPO})
        campos["chat_id"] = next(a["user"]["id"] for a in admins if a["status"] == "creator")
    if destino != "teste":                                 # apaga o anuncio de ontem (o banner do dia o substitui)
        try:
            with open(estado, encoding="utf-8") as f:
                antigo = json.load(f).get("mensagem")
            if antigo:
                api("deleteMessage", {"chat_id": GRUPO, "message_id": antigo})
        except (OSError, ValueError, urllib.error.HTTPError):
            pass
    campos["disable_notification"] = "true"
    r = api("sendPhoto", campos, [("photo", "banner.jpg", banner)])
    print("enviado, mensagem", r["message_id"])
    if destino != "teste":
        try:                                               # copia no Drive, pasta propria das parcerias
            sys.path.insert(0, os.path.join(RAIZ, "ferramentas"))
            import entrega
            entrega.guardar(("Lorivas", "Parcerias postadas", os.environ["PARCEIRO"], f"{hoje:%d-%m-%Y}"),
                            [("banner.jpg", banner)], entrega.limpo(legenda))
        except Exception as e:
            print("ATENCAO: parceria nao foi para o Drive:", repr(e))
        with open(estado, "w", encoding="utf-8") as f:
            json.dump({"mensagem": r["message_id"], "dia": str(hoje)}, f)
    if destino == "grupo":
        try:
            api("pinChatMessage", {"chat_id": GRUPO, "message_id": r["message_id"], "disable_notification": "true"})
        except urllib.error.HTTPError:
            print("nao consegui fixar (o bot precisa poder fixar mensagens)")


if __name__ == "__main__":
    main()
