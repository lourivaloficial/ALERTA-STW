"""Eventos semanais com hora marcada (ex.: Segunda da Dominacao).

Roda junto com o robo de noticias (a cada 5 min). Posta na hora do evento, e so se o site de
confirmacao ja tiver publicado a materia daquela semana (se o evento acabar, nada sai).

Teste sem enviar:  python robos/eventos.py teste
"""
import html, json, os, re, sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import urllib.request
import marca
import noticias

ESTADO = "estado/eventos_estado.json"
URL_CONFIRMA = "https://www.theclick.gg/category/games/fortnite/feed/"
BRT = timezone(timedelta(hours=-3))
DIAS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")

# Um item por evento. "dia": 0 = segunda ... 6 = domingo. Hora de Nova York (a da Epic).
# "confirma": trecho (minusculo) que precisa estar no titulo de uma materia recente.
EVENTOS = [
    {
        "id": "segunda-dominacao",
        "dia": 0, "hora_ny": 9, "dura": 24,      # 9h de Nova York
        "confirma": "mastery monday",
        "titulo": "Segunda da Dominação",
        "topicos": ["Mais Baús Elementais pelo mapa",
                    "2x XP Elemental e Poeira Elemental",
                    "2 Extratores Portáteis ao concluir Tarefas Diárias"],
    },
]


def hora_brt(hora_ny, data):
    """Hora de Nova York em horario de Brasilia (la tem horario de verao, aqui nao)."""
    marco = datetime(data.year, 3, 8).date()          # verao: do 2o domingo de marco...
    novembro = datetime(data.year, 11, 1).date()      # ...ao 1o domingo de novembro
    marco += timedelta(days=(6 - marco.weekday()) % 7)
    novembro += timedelta(days=(6 - novembro.weekday()) % 7)
    return hora_ny + (1 if marco <= data < novembro else 2)


def inicio_da_semana(ev, agora):
    dia = agora - timedelta(days=(agora.weekday() - ev["dia"]) % 7)
    return dia.replace(hour=hora_brt(ev["hora_ny"], dia.date()), minute=0, second=0, microsecond=0)


def janela(ev, agora):
    """(inicio, fim) da edicao que esta valendo agora, ou None."""
    inicio = inicio_da_semana(ev, agora)
    fim = inicio + timedelta(hours=ev["dura"])
    return (inicio, fim) if inicio <= agora < fim else None


def confirmado(feed, trecho, inicio):
    """Ha materia sobre o evento publicada perto desta edicao?"""
    for item in re.findall(r"<item\b.*?</item>", feed, re.S):
        titulo = re.search(r"<title>(.*?)</title>", item, re.S)
        data = re.search(r"<pubDate>(.*?)</pubDate>", item)
        if not titulo or not data or trecho not in html.unescape(titulo[1]).lower():
            continue
        if abs(parsedate_to_datetime(data[1].strip()) - inicio) <= timedelta(hours=36):
            return True
    return False


def ate(fim):
    return f"Até {DIAS[fim.weekday()]} ({fim:%d/%m}), às {fim.hour}h"


def arte(ev):
    """Arte oficial ja pronta (em portugues e com a logo) em arte/eventos/."""
    with open(os.path.join(marca.PASTA, "eventos", ev["id"] + ".jpg"), "rb") as f:
        return f.read()


def legenda(ev, inicio, fim):
    return (f"🚨 <b>{ev['titulo']}</b> • {inicio:%d/%m}\n\n"
            + "\n".join("• " + t for t in ev["topicos"])
            + f"\n\n⏳ {ate(fim)} (horário de Brasília)"
            + "\n\n💜 Use o código <b>lorivas</b> ao comprar. Vai ajudar muito!")


def main():
    agora = datetime.now(BRT)
    try:
        estado = json.load(open(ESTADO))
    except Exception:
        estado = {}
    feed = None
    for ev in EVENTOS:
        par = janela(ev, agora)
        if not par or estado.get(ev["id"]) == f"{par[0]:%Y-%m-%d}":
            continue
        inicio, fim = par
        if feed is None:
            req = urllib.request.Request(URL_CONFIRMA, headers=noticias.UA)
            feed = noticias.abrir(req, 60).decode("utf-8", "replace")
        if not confirmado(feed, ev["confirma"], inicio):
            print("sem confirmacao ainda:", ev["titulo"])
            continue
        a, leg = arte(ev), legenda(ev, inicio, fim)
        noticias.enviar_aviso(a, leg)
        noticias.para_o_drive(ev["titulo"], leg, a, "Epic Games (evento do jogo)")
        estado[ev["id"]] = f"{inicio:%Y-%m-%d}"
        json.dump(estado, open(ESTADO, "w"))
        print("evento avisado:", ev["titulo"])


if __name__ == "__main__":
    if sys.argv[1:] == ["teste"]:
        sys.stdout.reconfigure(encoding="utf-8")
        for ev in EVENTOS:
            inicio = inicio_da_semana(ev, datetime.now(BRT))
            print(len(arte(ev)), "bytes de arte\n" + legenda(ev, inicio, inicio + timedelta(hours=ev["dura"])))
    else:
        main()
