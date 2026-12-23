#!/usr/bin/env python3
"""Valdarno in Tasca: prepara la bozza della sera e la manda su Telegram.

Nessuna libreria da installare. Senza le variabili TELEGRAM_TOKEN e
TELEGRAM_CHAT_ID stampa tutto a schermo.

  python valdarno_in_tasca.py                    bozza per domani
  python valdarno_in_tasca.py --data 2026-12-24  bozza per un giorno preciso
  python valdarno_in_tasca.py --weekend          forza anche "Che si fa?"
"""
import argparse
import csv
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

QUI = Path(__file__).resolve().parent
ROMA = ZoneInfo("Europe/Rome")
CANALE = "https://whatsapp.com/channel/0029VbF2y1PBPzjQEDLj5f3y"
FIRMA = f"👉 Segui il canale: {CANALE}\n_Un progetto di ValdarnoPCHelp_"
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]

METEO_WEEKEND_URL = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
    "latitude": 43.52, "longitude": 11.57, "timezone": "Europe/Rome",
    "past_days": 5, "forecast_days": 7,
    "daily": "precipitation_sum,temperature_2m_max,wind_gusts_10m_max"})
METEO_URL = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
    "latitude": 43.523, "longitude": 11.569,
    "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
             "precipitation_probability_max,wind_gusts_10m_max,sunrise,sunset",
    "timezone": "Europe/Rome", "forecast_days": 7})

# Nel canale vanno solo titolo, testata e link: mai il testo degli articoli.
FEED = {
    "ValdarnoPost": "https://valdarnopost.it/feed/",
    "Valdarno24": "https://valdarno24.it/feed/",
    "Pro Loco San Giovanni": "https://news.prolocosangiovannivaldarno.it/feed/",
}
PAROLE = ["sciopero", "treni", "ferrovi", "a1", "autostrada", "strada", "viabilità",
          "chius", "ztl", "allerta", "acqua", "corrente", "scuol", "farmaci",
          "medic", "event", "concert", "spettacol", "mercat", "fiera", "festa",
          "sagra", "teatro", "cinema", "befana", "capodanno", "settimana dal"]


# Notizie che possono uscire nel canale: solo servizio, mai cronaca nera o politica.
UTILI = ["treni", "ferrovi", "pendolari", "sciopero", "a1", "autostrada", "strada", "viabilità",
         "ztl", "parchegg", "allerta", "acquedotto", "idric", "elettric", "rifiuti", "scuol",
         "asil", "ospedale", "medic", "farmaci", "vaccin", "sanit", "cup", "sportell", "bando",
         "bandi", "contribut", "bonus", "agevolazion", "iscrizion", "lavoro", "assunzion",
         "concorso", "tari", "imu", "bollett"]
ESCLUSE = ["mort", "vittim", "arrest", "denunci", "drog", "furt", "rapin", "ladr", "ferit",
           "codice rosso", "omicid", "violen", "suicid", "tribunale", "process", "attacca",
           "polemic", "consiglier", "opposizione", "partito", "elezion", "lutto", "addio"]


def data_it(g):
    return f"{GIORNI[g.weekday()]} {g.day} {MESI[g.month - 1]}"


def scarica(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ValdarnoInTasca/1.0",
                                               "Accept-Encoding": "gzip"})
    for tentativo in range(4):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                dati = r.read()
            break
        except urllib.error.HTTPError as err:
            # 429 = troppe richieste dallo stesso indirizzo: aspetta e riprova.
            if err.code != 429 or tentativo == 3:
                raise
            time.sleep(10 * (tentativo + 1))
    return gzip.decompress(dati) if dati[:2] == b"\x1f\x8b" else dati


def cielo(codice):
    for limite, testo in ((0, "☀️ sereno"), (2, "🌤️ poco nuvoloso"), (3, "☁️ nuvoloso"),
                          (48, "🌫️ nebbia"), (57, "🌦️ pioviggine"), (67, "🌧️ pioggia"),
                          (77, "❄️ neve"), (82, "🌧️ rovesci"), (86, "❄️ neve"),
                          (99, "⛈️ temporali")):
        if codice <= limite:
            return testo
    return "meteo variabile"


def blocco_meteo(giorno, grezzo):
    d = json.loads(grezzo)["daily"]
    i = d["time"].index(giorno.isoformat())
    minima, massima = d["temperature_2m_min"][i], d["temperature_2m_max"][i]
    righe = [f"{cielo(d['weather_code'][i])}, da {round(minima)}° a {round(massima)}°",
             f"☔ Pioggia {d['precipitation_probability_max'][i]}% · "
             f"💨 Raffiche {round(d['wind_gusts_10m_max'][i])} km/h",
             f"🌅 Alba {d['sunrise'][i][-5:]} · 🌇 Tramonto {d['sunset'][i][-5:]}"]
    if minima <= 1:
        righe.append("❄️ Possibile ghiaccio al mattino")
    return blocco("🌡️ METEO", righe, ["Open-Meteo, previsione per Montevarchi"])


def blocco(titolo, righe, fonti):
    elenco = ", ".join(dict.fromkeys(f for f in fonti if f))
    coda = [f"_Fonte: {elenco}_"] if elenco else []
    return "\n".join([f"*{titolo}*", *righe, *coda])


def leggi_csv(nome):
    with open(QUI / nome, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def eventi_tra(eventi, dal, al):
    trovati = [e for e in eventi if dal <= date.fromisoformat(e["data"]) <= al]
    return sorted(trovati, key=lambda e: (e["data"], e["ora"] or "99"))


def riga_evento(e):
    ora = e["ora"]
    if ora[:1].isdigit():
        ora = "ore " + ora
    return f"{e['emoji'] or '📍'} *{e['titolo']}*\n{ora or 'orario da confermare'} · {e['luogo']}"


def in_corso(righe, giorno):
    return [r for r in righe
            if date.fromisoformat(r["dal"]) <= giorno <= date.fromisoformat(r["al"])]


def blocco_farmacie(giorno, farmacie):
    # I turni ancora da verificare vanno solo nel promemoria, mai nel canale.
    turni = [f for f in in_corso(farmacie, giorno) if not f["verificare"]]
    if not turni:
        return blocco("💊 FARMACIE DI TURNO", ["https://www.farmaciediturno.org"], [])
    righe, zona = [], None
    for f in turni:
        if f["zona"] != zona:
            zona = f["zona"]
            righe.append(f"📍 {zona}")
        servizio = f"{f['servizio']}: " if f["servizio"] else ""
        righe.append(f"- {servizio}{f['farmacia']}")
    righe.append("Altre zone: https://www.farmaciediturno.org")
    righe.append("Telefona prima di andare.")
    return blocco("💊 FARMACIE DI TURNO", righe, [f["fonte"] for f in turni])


def bozza_sera(giorno, eventi, avvisi, farmacie, meteo, novita=None, scadenze=()):
    parti = [f"📲 *VALDARNO IN TASCA*\nDomani, {data_it(giorno)}"]
    attivi = in_corso(avvisi, giorno)
    if attivi:
        parti.append(blocco("⚠️ DA SAPERE", [f"- {a['testo']}" for a in attivi],
                            [a["fonte"] for a in attivi]))
    vicine = ricorda_scadenze(giorno, scadenze)
    if vicine:
        parti.append(vicine)
    if meteo:
        parti.append(meteo)
    if novita:
        parti.append(novita)
    parti.append(blocco_farmacie(giorno, farmacie))
    trovati = eventi_tra(eventi, giorno, giorno)
    if trovati:
        parti.append(blocco("📅 COSA FARE", ["\n\n".join(map(riga_evento, trovati)), ""],
                            [e["fonte"] for e in trovati]))
    else:
        prossimi = eventi_tra(eventi, giorno, giorno + timedelta(days=7))[:2]
        if prossimi:
            righe = [f"{riga_evento(e)}\n{data_it(date.fromisoformat(e['data']))}"
                     for e in prossimi]
            parti.append(blocco("📅 PROSSIMAMENTE", righe, [e["fonte"] for e in prossimi]))
    parti.append(FIRMA)
    return "\n\n".join(parti)


def bozza_weekend(giovedi, eventi):
    lista = eventi_tra(eventi, giovedi, giovedi + timedelta(days=3))
    if not lista:
        return None
    parti = ["🎉 *CHE SI FA IN VALDARNO?*\nDa giovedì a domenica"]
    for giorno in dict.fromkeys(e["data"] for e in lista):
        del_giorno = [e for e in lista if e["data"] == giorno]
        parti.append(blocco("🗓️ " + data_it(date.fromisoformat(giorno)).upper(),
                            ["\n\n".join(map(riga_evento, del_giorno)), ""],
                            [e["fonte"] for e in del_giorno]))
    parti.append("Controlla gli orari con gli organizzatori.\n"
                 "📲 Ti è utile? Giralo a un amico.\n\n" + FIRMA)
    return "\n\n".join(parti)


def tempo_da_passeggiata(venerdi, grezzo):
    """Sabato e domenica asciutti e miti, e terreno non bagnato dai giorni prima."""
    d = json.loads(grezzo)["daily"]
    i = d["time"].index((venerdi + timedelta(days=1)).isoformat())
    pioggia = d["precipitation_sum"][max(0, i - 4):i + 2]
    massime, raffiche = d["temperature_2m_max"][i:i + 2], d["wind_gusts_10m_max"][i:i + 2]
    if len(massime) < 2 or None in pioggia + massime + raffiche:
        return False
    return (sum(pioggia) <= 2 and 9 <= min(massime) and max(massime) <= 31
            and max(raffiche) <= 45)


def bozza_idee(venerdi, idee, bel_tempo):
    """Un solo luogo: all'aperto se il tempo lo permette, altrimenti al chiuso."""
    settimana = {i["tipo"]: i for i in idee if i["venerdi"] == venerdi.isoformat()}
    i = (settimana.get("aperto") if bel_tempo else None) or settimana.get("chiuso")
    if not i:
        return None
    perche = ("🌤️ Il weekend si annuncia asciutto: si può stare fuori."
              if i["tipo"] == "aperto" else "🏛️ Al coperto, va bene con qualsiasi tempo.")
    return "\n\n".join([
        "💡 *UN'IDEA PER IL WEEKEND*", perche,
        f"*{i['luogo']}*\n📍 {i['dove']}\n{i['perche']}\nℹ️ {i['consiglio']}",
        f"_Fonte: {i['fonte']}_ {i['link']}", FIRMA])


def bozza_sondaggio(giorno, sondaggi):
    for s in sondaggi:
        if s["giorno"] == giorno.isoformat():
            opzioni = "\n".join(f"- {o}" for o in s["opzioni"].split("|"))
            return (f"📊 *SONDAGGIO DA CREARE NEL CANALE*\n\nDomanda:\n{s['domanda']}\n\n"
                    f"Risposte:\n{opzioni}\n\n_Per te, da non pubblicare: {s['dopo']}_")
    return None


def scadenze_tra(scadenze, dal, al):
    trovate = [s for s in scadenze if dal <= date.fromisoformat(s["data"]) <= al]
    return sorted(trovate, key=lambda s: s["data"])


def ricorda_scadenze(giorno, scadenze):
    """Promemoria nel messaggio serale: una settimana prima e la vigilia."""
    vicine = [s for s in scadenze
              if (date.fromisoformat(s["data"]) - giorno).days in (0, 7)]
    if not vicine:
        return None
    return blocco("⏰ SCADENZE", [f"{s['emoji']} *{s['titolo']}*\n{s['testo']}\n{s['link']}"
                                  for s in vicine], [s["fonte"] for s in vicine])


def bozza_scadenze(lunedi, scadenze, massimo=6):
    trovate = scadenze_tra(scadenze, lunedi, lunedi + timedelta(days=45))[:massimo]
    if not trovate:
        return None
    voci = [f"{s['emoji']} *{s['titolo']}*\n{s['testo']}\n_Fonte: {s['fonte']}_ {s['link']}"
            for s in trovate]
    return "\n\n".join(["🗓️ *SCADENZE E BANDI*\nDa segnare nelle prossime settimane", *voci,
                         "Prima di fare domanda controlla requisiti e date sul sito indicato.",
                         FIRMA])


def bozza_curiosita(sabato, curiosita):
    for c in curiosita:
        if c["sabato"] == sabato.isoformat():
            return "\n\n".join(["🔎 *LO SAPEVI?*", f"*{c['titolo']}*\n{c['testo']}",
                                f"_Fonte: {c['fonte']}_ {c['link']}", FIRMA])
    return None


def bozza_fuoriporta(giovedi, gite):
    domenica = giovedi + timedelta(days=3)
    lista = [g for g in gite if date.fromisoformat(g["dal"]) <= domenica
             and date.fromisoformat(g["al"]) >= giovedi]
    if not lista:
        return None
    parti = ["🚗 *FUORI PORTA*\nIdee per il weekend vicino al Valdarno"]
    for area in dict.fromkeys(g["area"] for g in lista):
        voci = [g for g in lista if g["area"] == area]
        righe = [f"{g['emoji']} *{g['titolo']}*\n{g['quando']} · {g['luogo']}" for g in voci]
        parti.append(blocco("📍 " + area.upper(), ["\n\n".join(righe), ""],
                            [g["fonte"] for g in voci]))
    parti.append("Controlla gli orari con gli organizzatori.\n\n" + FIRMA)
    return "\n\n".join(parti)


def contiene(titolo, elenco):
    """Le parole corte (a1, ztl) valgono solo intere, le altre anche a inizio parola."""
    testo = " ".join("".join(c if c.isalnum() else " " for c in titolo.lower()).split())
    parole = testo.split()
    return any((p in parole) if len(p) <= 3 else (" " + p in " " + testo) for p in elenco)


def leggi_notizie(grezzo, adesso):
    """(titolo, link) delle ultime 24 ore."""
    trovate = []
    for item in ET.fromstring(grezzo).iter("item"):
        titolo = " ".join((item.findtext("title") or "").split())
        quando = item.findtext("pubDate")
        if not titolo or not quando:
            continue
        pubblicato = parsedate_to_datetime(quando)
        if pubblicato.tzinfo is None:
            pubblicato = pubblicato.replace(tzinfo=timezone.utc)
        if adesso - pubblicato <= timedelta(hours=24):
            trovate.append((titolo, (item.findtext("link") or "").strip()))
    return trovate


def raccogli(adesso, problemi):
    """Tutte le notizie per testata. Una fonte rotta non deve fermare le altre."""
    tutte = {}
    for nome, url in FEED.items():
        try:
            tutte[nome] = leggi_notizie(scarica(url), adesso)
        except Exception as err:
            problemi.append(f"{nome}: {err}")
    return tutte


def blocco_notizie(tutte, massimo=3):
    scelte, argomenti = [], []
    testate = [[(n, t, l) for t, l in voci] for n, voci in tutte.items()]
    # Una per testata a turno, saltando chi parla dello stesso argomento.
    for giro in range(max(map(len, testate), default=0)):
        for voci in testate:
            if giro >= len(voci) or len(scelte) == massimo:
                continue
            nome, titolo, link = voci[giro]
            if not contiene(titolo, UTILI) or contiene(titolo, ESCLUSE):
                continue
            chiavi = {"".join(c for c in p if c.isalnum())[:6] for p in titolo.lower().split()
                      if len(p) > 4}
            if any(len(chiavi & altre) >= 2 for altre in argomenti):
                continue
            argomenti.append(chiavi)
            scelte.append(f"- {titolo}\n_{nome}_ {link}")
    return blocco("📰 NOTIZIE UTILI", scelte, []) if scelte else None


def promemoria(giorno, eventi, farmacie, tutte, problemi):
    righe = ["DA CONTROLLARE (solo per te)", ""]
    for e in eventi_tra(eventi, giorno, giorno + timedelta(days=4)):
        if not e["ora"]:
            righe.append(f"• Manca l'orario: {e['titolo']} ({e['data']}) {e['link']}")
    for f in in_corso(farmacie, giorno):
        if f["verificare"]:
            righe.append(f"• Farmacia {f['zona']}: {f['verificare']} {f['link']}")
    for zona in dict.fromkeys(f["zona"] for f in farmacie):
        fine = max(f["al"] for f in farmacie if f["zona"] == zona)
        if date.fromisoformat(fine) < giorno + timedelta(days=7):
            righe.append(f"• Turni farmacie {zona}: il calendario finisce il {fine}, va aggiornato")
    for nome, voci in tutte.items():
        trovate = [f"• {t}\n  {l}" for t, l in voci if contiene(t, PAROLE + UTILI)]
        if trovate:
            righe += ["", nome] + trovate[:8]
    if problemi:
        righe += ["", "DA SISTEMARE"] + [f"• {p}" for p in problemi]
    if len(righe) == 2:
        righe.append("Niente da segnalare.")
    return "\n".join(righe)


def invia(testo):
    # Dal telefono si incollano facilmente spazi, a capo o virgolette.
    token = "".join(os.getenv("TELEGRAM_TOKEN", "").split()).strip("\"'")
    chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if os.getenv("GITHUB_ACTIONS") and not token:
        if os.getenv("TOKEN_IN_VARIABLES") == "true":
            esci("ERRORE: il token è tra le Variables, che non sono nascoste. "
                 "Cancellalo da lì e aggiungilo in Secrets.")
        esci("ERRORE: manca il Secret TELEGRAM_TOKEN (controlla il nome).")
    if not (token and chat):
        print(testo, "\n" + "-" * 40)
        return
    for i in range(0, len(testo), 4000):
        corpo = urllib.parse.urlencode({"chat_id": chat, "text": testo[i:i + 4000],
                                        "disable_web_page_preview": "true"}).encode()
        try:
            urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage",
                                   corpo, timeout=25).close()
        except Exception as err:
            # L'indirizzo contiene il token: non va mai scritto nel log.
            esci("ERRORE TELEGRAM: " + spiega(err))


def esci(messaggio):
    """Chiude con errore; su GitHub lo mostra anche nella pagina della prova."""
    if os.getenv("GITHUB_ACTIONS"):
        print(f"::error::{messaggio}", flush=True)
    sys.exit(messaggio)


def spiega(err):
    codice = getattr(err, "code", None)
    if codice in (401, 404):
        return f"{codice}, token sbagliato o revocato. Reinserisci il Secret TELEGRAM_TOKEN."
    if codice in (400, 403):
        return (f"{codice}, il bot non può scriverti. Apri il bot, premi Avvia e "
                "controlla il chat id.")
    return f"{type(err).__name__} {codice or ''}".strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=date.fromisoformat)
    ap.add_argument("--weekend", action="store_true")
    arg = ap.parse_args()
    adesso = datetime.now(ROMA)
    giorno = arg.data or adesso.date() + timedelta(days=1)
    eventi, avvisi = leggi_csv("eventi.csv"), leggi_csv("avvisi.csv")
    farmacie, problemi = leggi_csv("farmacie.csv"), []
    try:
        meteo = blocco_meteo(giorno, scarica(METEO_URL))
    except Exception as err:
        meteo = None
        problemi.append(f"Meteo: {err}")
    tutte = raccogli(adesso, problemi)
    scadenze = leggi_csv("scadenze.csv")
    invia(bozza_sera(giorno, eventi, avvisi, farmacie, meteo, blocco_notizie(tutte), scadenze))
    if giorno.weekday() == 0:
        testo = bozza_scadenze(giorno, scadenze)
        if testo:
            invia(testo)
        if len(scadenze_tra(scadenze, giorno, giorno + timedelta(days=45))) < 3:
            problemi.append("Scadenze e bandi: ne restano poche in scadenze.csv")
    if giorno.weekday() == 5 and giorno >= date(2027, 1, 9):
        testo = bozza_curiosita(giorno, leggi_csv("curiosita.csv"))
        if testo:
            invia(testo)
        else:
            problemi.append("Lo sapevi?: manca la curiosità di questo sabato in curiosita.csv")
    if arg.weekend or giorno.weekday() == 3:
        giovedi = giorno + timedelta(days=(3 - giorno.weekday()) % 7)
        for testo in (bozza_weekend(giovedi, eventi),
                      bozza_fuoriporta(giovedi, leggi_csv("fuoriporta.csv"))):
            if testo:
                invia(testo)
    if giorno.weekday() == 4 and giorno >= date(2027, 1, 8):
        try:
            bel_tempo = tempo_da_passeggiata(giorno, scarica(METEO_WEEKEND_URL))
        except Exception as err:
            bel_tempo = False
            problemi.append(f"Meteo del weekend: {err}. Ho scelto un'idea al chiuso")
        testo = bozza_idee(giorno, leggi_csv("idee.csv"), bel_tempo)
        if testo:
            invia(testo)
        else:
            problemi.append("Idea per il weekend: manca un luogo adatto in idee.csv")
    sondaggio = bozza_sondaggio(giorno, leggi_csv("sondaggi.csv"))
    if sondaggio:
        invia(sondaggio)
    invia(promemoria(giorno, eventi, farmacie, tutte, problemi))


if __name__ == "__main__":
    main()
