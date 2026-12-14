"""Manda o que estiver em enviar/ para a conversa privada do dono com o bot: imagens como arquivo (sem perder
qualidade) e legenda.txt como mensagem. Roda no workflow "Enviar no privado" quando a pasta muda."""
import json, os, time, urllib.error, urllib.request, uuid

TOKEN = os.environ["TELEGRAM_TOKEN"]
GRUPO = os.environ["TELEGRAM_CHAT_ID"]
PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "enviar")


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
            return json.loads(urllib.request.urlopen(req, timeout=180).read())["result"]
        except urllib.error.HTTPError as e:
            erro = json.loads(e.read() or b"{}")
            print(metodo, "recusado:", e.code, erro.get("description"))      # nao traz token nem id
            if e.code != 429 or tentativa == 2:
                raise
            time.sleep(erro.get("parameters", {}).get("retry_after", 30) + 1)


def main():
    admins = api("getChatAdministrators", {"chat_id": GRUPO})
    dono = next(a["user"]["id"] for a in admins if a["status"] == "creator")      # nao imprimir: repositorio publico
    nomes = sorted(os.listdir(PASTA))
    if "legenda.txt" in nomes:                                                    # a legenda vai na frente
        nomes.remove("legenda.txt")
        with open(os.path.join(PASTA, "legenda.txt"), encoding="utf-8-sig") as f:
            api("sendMessage", {"chat_id": dono, "text": f.read().strip()})
    for i in range(0, len(nomes), 10):                  # album: chega junto e na ordem dos nomes
        grupo = []
        for nome in nomes[i:i + 10]:
            with open(os.path.join(PASTA, nome), "rb") as f:
                grupo.append((nome, f.read()))
        if len(grupo) == 1:
            api("sendDocument", {"chat_id": dono}, [("document", *grupo[0])])
        else:
            midia = [{"type": "document", "media": f"attach://f{n}"} for n in range(len(grupo))]
            api("sendMediaGroup", {"chat_id": dono, "media": json.dumps(midia)},
                [(f"f{n}", nome, dados) for n, (nome, dados) in enumerate(grupo)])
        print("enviados:", ", ".join(nome for nome, _ in grupo))


if __name__ == "__main__":
    main()
