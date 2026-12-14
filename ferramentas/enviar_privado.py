"""Manda o que estiver em enviar/ para a conversa privada do dono com o bot: imagens como arquivo (sem perder
qualidade) e legenda.txt como mensagem. Roda no workflow "Enviar no privado" quando a pasta muda."""
import json, os, urllib.request, uuid

TOKEN = os.environ["TELEGRAM_TOKEN"]
GRUPO = os.environ["TELEGRAM_CHAT_ID"]
PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "enviar")


def api(metodo, campos, arquivo=None):
    b = uuid.uuid4().hex
    corpo = b""
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    if arquivo:
        nome, dados = arquivo
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="document"; filename="{nome}"\r\n'
                  f'Content-Type: application/octet-stream\r\n\r\n').encode() + dados + b"\r\n"
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/{metodo}", data=corpo + f"--{b}--\r\n".encode(),
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return json.loads(urllib.request.urlopen(req, timeout=120).read())["result"]


def main():
    admins = api("getChatAdministrators", {"chat_id": GRUPO})
    dono = next(a["user"]["id"] for a in admins if a["status"] == "creator")      # nao imprimir: repositorio publico
    for nome in sorted(os.listdir(PASTA)):
        caminho = os.path.join(PASTA, nome)
        if nome == "legenda.txt":
            with open(caminho, encoding="utf-8") as f:
                api("sendMessage", {"chat_id": dono, "text": f.read().strip()})
        else:
            with open(caminho, "rb") as f:
                api("sendDocument", {"chat_id": dono}, (nome, f.read()))
        print("enviado:", nome)


if __name__ == "__main__":
    main()
