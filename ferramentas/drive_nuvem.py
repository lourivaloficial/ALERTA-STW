"""Envia as artes para o Google Drive do dono (usado no GitHub, com o PC desligado).

  python ferramentas/drive_nuvem.py autorizar [arquivo.json] [--leitura]
      --leitura: chave SO DE LEITURA (drive.readonly) para o Secret GDRIVE_LEITURA; a GDRIVE_LOGIN continua a mesma.
      Uma vez so, no PC: abre o Google para o dono autorizar e deixa a chave na area de transferencia,
      para colar no Secret GDRIVE_LOGIN do GitHub. A chave nunca e impressa nem salva em arquivo.

Permissao pedida: drive.file, ou seja, o robo so enxerga o que ele mesmo criou no Drive."""
import base64, glob, hashlib, http.server, json, os, re, secrets, struct, subprocess, sys, time, urllib.parse, urllib.request, uuid, webbrowser

ESCOPO = "https://www.googleapis.com/auth/drive.file"
ESCOPO_LEITURA = "https://www.googleapis.com/auth/drive.readonly"     # so ler (ve os arquivos do Muse; nao grava nada)
URL_TOKEN = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/drive/v3/files"
ENVIO = "https://www.googleapis.com/upload/drive/v3/files"
PASTA_MIME = "application/vnd.google-apps.folder"


def pedir(url, dados=None, cabecalhos=None, metodo=None):
    req = urllib.request.Request(url, data=dados, headers=cabecalhos or {}, method=metodo)
    return json.loads(urllib.request.urlopen(req, timeout=120).read().decode())


def com_data(nome, jpg):
    """A galeria do celular ordena pela data da foto, nao pelo nome: carimba a imagem 1 como a mais nova."""
    n = re.search(r"\d+", nome)
    if not n or jpg[:2] != b"\xff\xd8":
        return jpg
    hora = time.gmtime(time.time() - 3 * 3600 - int(n.group()))          # horario de Brasilia, 1 s por posicao
    texto = time.strftime("%Y:%m:%d %H:%M:%S", hora).encode() + b"\0"
    # EXIF minimo: DateTime e, no bloco Exif, DateTimeOriginal
    tiff = (b"II*\0" + struct.pack("<I", 8)
            + struct.pack("<H", 2) + struct.pack("<HHII", 0x0132, 2, 20, 38) + struct.pack("<HHII", 0x8769, 4, 1, 58)
            + struct.pack("<I", 0) + texto
            + struct.pack("<H", 1) + struct.pack("<HHII", 0x9003, 2, 20, 76) + struct.pack("<I", 0) + texto)
    dados = b"Exif\0\0" + tiff
    return jpg[:2] + b"\xff\xe1" + struct.pack(">H", len(dados) + 2) + dados + jpg[2:]


class Drive:
    def __init__(self, login):
        d = json.loads(login)
        r = pedir(URL_TOKEN, urllib.parse.urlencode({
            "client_id": d["client_id"], "client_secret": d["client_secret"],
            "refresh_token": d["refresh_token"], "grant_type": "refresh_token"}).encode())
        self.cab = {"Authorization": "Bearer " + r["access_token"]}

    def achar(self, nome, pai):
        n = nome.replace("\\", "\\\\").replace("'", "\\'")
        q = f"name = '{n}' and '{pai}' in parents and trashed = false"
        r = pedir(API + "?" + urllib.parse.urlencode({"q": q, "fields": "files(id)"}), cabecalhos=self.cab)
        return r["files"][0]["id"] if r["files"] else None

    def pasta(self, *nomes):
        """Id de Meu Drive/nomes[0]/nomes[1]/..., criando o que faltar."""
        pai = "root"
        for nome in nomes:
            achada = self.achar(nome, pai)
            if not achada:
                corpo = json.dumps({"name": nome, "mimeType": PASTA_MIME, "parents": [pai]}).encode()
                achada = pedir(API, corpo, {**self.cab, "Content-Type": "application/json"})["id"]
            pai = achada
        return pai

    def ler(self, pai, nome):
        """Conteudo (bytes) do arquivo da pasta, ou None se nao existir."""
        achado = self.achar(nome, pai)
        if not achado:
            return None
        req = urllib.request.Request(f"{API}/{achado}?alt=media", headers=self.cab)
        return urllib.request.urlopen(req, timeout=120).read()

    def caminho(self, *nomes):
        """Id de Meu Drive/nomes[0]/nomes[1]/... SEM criar nada (serve com a chave so de leitura); None se faltar."""
        pai = "root"
        for nome in nomes:
            pai = self.achar(nome, pai)
            if not pai:
                return None
        return pai

    def filhos(self, pai):
        """Arquivos e pastas dentro de `pai`: [{id, name, mimeType, modifiedTime, size}]."""
        saida, pagina = [], None
        while True:
            consulta = {"q": f"'{pai}' in parents and trashed = false", "pageSize": 200,
                        "fields": "nextPageToken,files(id,name,mimeType,modifiedTime,size)"}
            if pagina:
                consulta["pageToken"] = pagina
            r = pedir(API + "?" + urllib.parse.urlencode(consulta), cabecalhos=self.cab)
            saida += r["files"]
            pagina = r.get("nextPageToken")
            if not pagina:
                return saida

    def baixar(self, ident):
        req = urllib.request.Request(f"{API}/{ident}?alt=media", headers=self.cab)
        return urllib.request.urlopen(req, timeout=180).read()

    def manter_so(self, pai, nomes, padrao=r".*\.jpg$"):
        """Ao refazer uma pasta: manda para a lixeira as imagens (que casam com `padrao`) que nao estao em `nomes`,
        para nao sobrar resíduo da rodada anterior. So mexe no que o proprio robo criou."""
        q = f"'{pai}' in parents and trashed = false"
        r = pedir(API + "?" + urllib.parse.urlencode({"q": q, "fields": "files(id,name)", "pageSize": 200}),
                  cabecalhos=self.cab)
        for f in r["files"]:
            if re.match(padrao, f["name"]) and f["name"] not in nomes:
                pedir(f"{API}/{f['id']}", json.dumps({"trashed": True}).encode(),
                      {**self.cab, "Content-Type": "application/json"}, "PATCH")
                print("residuo da rodada anterior na lixeira:", f["name"])

    def enviar(self, pai, nome, dados):
        """Cria o arquivo na pasta; se ja existe um com esse nome, troca o conteudo."""
        tipo = ("image/jpeg" if nome.endswith(".jpg") else "image/png" if nome.endswith(".png")
                else "video/mp4" if nome.endswith(".mp4") else "text/plain")
        if tipo == "image/jpeg":
            dados = com_data(nome, dados)
        antigo = self.achar(nome, pai)
        info = {"name": nome} if antigo else {"name": nome, "parents": [pai]}
        b = uuid.uuid4().hex
        corpo = (f"--{b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(info)}\r\n"
                 f"--{b}\r\nContent-Type: {tipo}\r\n\r\n").encode() + dados + f"\r\n--{b}--\r\n".encode()
        url = f"{ENVIO}/{antigo}" if antigo else ENVIO
        pedir(url + "?uploadType=multipart", corpo,
              {**self.cab, "Content-Type": f"multipart/related; boundary={b}"}, "PATCH" if antigo else "POST")


def autorizar(arquivo, leitura=False):
    escopo = ESCOPO_LEITURA if leitura else ESCOPO
    d = json.load(open(arquivo, encoding="utf-8"))
    d = d.get("installed") or d.get("web") or d
    recebido = {}
    estado = secrets.token_urlsafe(16)
    verificador = secrets.token_urlsafe(48)
    desafio = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).decode().rstrip("=")

    class Volta(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state") == [estado]:
                recebido.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<h2>Pronto. Pode fechar esta janela.</h2>".encode())

        def log_message(self, *a):
            pass

    servidor = http.server.HTTPServer(("127.0.0.1", 0), Volta)
    servidor.timeout = 600
    volta = f"http://127.0.0.1:{servidor.server_port}"
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": d["client_id"], "redirect_uri": volta, "response_type": "code", "scope": escopo,
        "access_type": "offline", "prompt": "consent", "state": estado,
        "code_challenge": desafio, "code_challenge_method": "S256"})
    print("Abrindo o navegador: entre na conta dos 2 TB e clique em Permitir.")
    webbrowser.open(url)
    limite = time.time() + 600
    while not recebido and time.time() < limite:
        servidor.handle_request()
    if "code" not in recebido:
        sys.exit("O Google não autorizou: " + recebido.get("error", "sem resposta"))
    r = pedir(URL_TOKEN, urllib.parse.urlencode({
        "client_id": d["client_id"], "client_secret": d["client_secret"], "code": recebido["code"],
        "redirect_uri": volta, "grant_type": "authorization_code", "code_verifier": verificador}).encode())
    login = json.dumps({"client_id": d["client_id"], "client_secret": d["client_secret"],
                        "refresh_token": r["refresh_token"]})
    if not leitura:
        Drive(login)                                        # confere que a chave funciona
    subprocess.run("clip", input=login.encode("ascii"), check=True)
    print("Autorizado. A chave está copiada: cole no Secret " + ("GDRIVE_LEITURA" if leitura else "GDRIVE_LOGIN") + " do GitHub (Ctrl+V).")


def main():
    if len(sys.argv) < 2 or sys.argv[1] != "autorizar":
        sys.exit(__doc__)
    args = [a for a in sys.argv[2:] if a != "--leitura"]
    if args:
        arquivo = args[0]
    else:
        baixados = glob.glob(os.path.join(os.path.expanduser("~"), "Downloads", "client_secret*.json"))
        if not baixados:
            sys.exit("Não achei o arquivo client_secret...json na pasta Downloads.")
        arquivo = max(baixados, key=os.path.getmtime)
    autorizar(arquivo, "--leitura" in sys.argv)


if __name__ == "__main__":
    main()
