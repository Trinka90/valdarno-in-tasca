#!/usr/bin/env python3
"""Valdarno in Tasca: prepara i messaggi del canale e li manda su Telegram.

  lunedì     una cosa da non dimenticare (scadenze.csv)
  mercoledì  il consiglio digitale (consigli.csv)
  giovedì    il weekend: eventi, un'idea, farmacie di turno
  sabato     una curiosità o un sondaggio
  sempre     avvisi per domani, solo se c'è qualcosa da dire

Nessuna libreria da installare. Senza le variabili TELEGRAM_TOKEN e
TELEGRAM_CHAT_ID stampa tutto a schermo.

  python valdarno_in_tasca.py                    messaggio di stasera
  python valdarno_in_tasca.py --data 2026-12-24  messaggio di quella sera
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

# Festivi oltre alle domeniche. Le Pasquette vanno aggiunte a mano.
FESTIVI = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}
PASQUETTE = {date(2027, 3, 29), date(2028, 4, 17)}

METEO_WEEKEND_URL = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
    "latitude": 43.52, "longitude": 11.57, "timezone": "Europe/Rome",
    "past_days": 5, "forecast_days": 7,
    "daily": "precipitation_sum,temperature_2m_max,wind_gusts_10m_max"})
METEO_URL = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
    "latitude": 43.523, "longitude": 11.569,
    "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
             "wind_gusts_10m_max",
    "timezone": "Europe/Rome", "forecast_days": 7})

# Nel canale vanno solo titolo, testata e link: mai il testo degli articoli.
FEED = {
    "ValdarnoPost": "https://valdarnopost.it/feed/",
    "Valdarno24": "https://valdarno24.it/feed/",
    "Pro Loco San Giovanni": "https://news.prolocosangiovannivaldarno.it/feed/",
}
# Notizie da segnalare a chi gestisce il canale: solo servizio, mai cronaca nera o politica.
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


def allerta_meteo(giorno, grezzo):
    """Solo il tempo che cambia i programmi: per il resto c'è il telefono."""
    d = json.loads(grezzo)["daily"]
    i = d["time"].index(giorno.isoformat())
    codice, vento = d["weather_code"][i], d["wind_gusts_10m_max"][i]
    minima, massima = d["temperature_2m_min"][i], d["temperature_2m_max"][i]
    righe = []
    if codice in (71, 73, 75, 77, 85, 86):
        righe.append("❄️ È prevista neve")
    if codice in (56, 57, 66, 67):
        righe.append("🧊 È prevista pioggia che gela: attenzione alle strade")
    if codice in (65, 82):
        righe.append("🌧️ È prevista pioggia forte")
    if codice >= 95:
        righe.append("⛈️ Sono previsti temporali")
    if vento >= 60:
        righe.append(f"💨 Raffiche fino a {round(vento)} km/h")
    if minima <= -3:
        righe.append(f"🥶 Gelo: minima di {round(minima)}°. Occhio a ghiaccio e contatori dell'acqua")
    if massima >= 37:
        righe.append(f"🥵 Caldo forte: fino a {round(massima)}°")
    if not righe:
        return None
    righe.append("Allerte ufficiali: https://www.cfr.toscana.it")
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


def festivo(giorno):
    return (giorno.month, giorno.day) in FESTIVI or giorno in PASQUETTE


def periodo(f, dal, al):
    """Scrive i giorni solo se il turno non copre tutto il periodo."""
    inizio = max(dal, date.fromisoformat(f["dal"]))
    fine = min(al, date.fromisoformat(f["al"]))
    if (inizio, fine) == (dal, al):
        return ""
    if inizio == fine:
        return f" ({GIORNI[inizio.weekday()]})"
    return f" ({GIORNI[inizio.weekday()]}-{GIORNI[fine.weekday()]})"


def blocco_farmacie(dal, al, farmacie):
    # I turni ancora da verificare vanno solo nel promemoria, mai nel canale.
    turni = [f for f in farmacie if not f["verificare"]
             and date.fromisoformat(f["dal"]) <= al and date.fromisoformat(f["al"]) >= dal]
    if not turni:
        return blocco("💊 FARMACIE DI TURNO", ["https://www.farmaciediturno.org"], [])
    righe = []
    for zona in dict.fromkeys(f["zona"] for f in turni):
        righe.append(f"📍 {zona}")
        for f in turni:
            if f["zona"] == zona:
                servizio = f"{f['servizio']}: " if f["servizio"] else ""
                righe.append(f"- {servizio}{f['farmacia']}{periodo(f, dal, al)}")
    righe.append("Altre zone: https://www.farmaciediturno.org")
    righe.append("Telefona prima di andare.")
    return blocco("💊 FARMACIE DI TURNO", righe, [f["fonte"] for f in turni])


def avvisi_per(domani, avvisi, scadenze, farmacie, meteo):
    """Blocchi da pubblicare stasera per domani. Lista vuota se non c'è niente."""
    parti = []
    nuovi = [a for a in avvisi if a["dal"] == domani.isoformat()]
    if nuovi:
        parti.append(blocco("⚠️ DA SAPERE", [f"- {a['testo']}" for a in nuovi],
                            [a["fonte"] for a in nuovi]))
    # Si ricordano solo le scadenze di cui il canale ha già parlato.
    ultime = [s for s in scadenze if s["esce"] and s["data"] == domani.isoformat()]
    if ultime:
        parti.append(blocco("⏰ DA FARE ENTRO DOMANI",
                            [f"{s['emoji']} {s['titolo']}" for s in ultime],
                            [s["fonte"] for s in ultime]))
    if meteo:
        parti.append(meteo)
    # Venerdì, sabato e domenica sono già nel messaggio del giovedì.
    if festivo(domani) and domani.weekday() < 4:
        parti.append(blocco_farmacie(domani, domani, farmacie))
    return parti


def rubrica_scadenza(oggi, scadenze):
    voci = [s for s in scadenze if s["esce"] == oggi.isoformat()]
    if not voci:
        return []
    return ["📌 *DA NON DIMENTICARE*"] + [
        f"{s['emoji']} *{s['titolo']}*\n{s['testo']}\n_Fonte: {s['fonte']}_ {s['link']}"
        for s in voci] + ["Controlla requisiti e date sul sito prima di fare domanda."]


def rubrica_consiglio(oggi, consigli):
    for c in consigli:
        if c["mercoledi"] == oggi.isoformat():
            passi = "\n".join(f"{n}. {p}" for n, p in enumerate(c["passi"].split("|"), 1))
            return ["💻 *IL CONSIGLIO DIGITALE*", f"*{c['titolo']}*\n{c['testo']}",
                    f"*Cosa fare*\n{passi}", f"👉 {c['ricorda']}",
                    f"_Fonte: {c['fonte']}_ {c['link']}",
                    "Hai un dubbio su telefono o computer? Scrivi in privato alla pagina "
                    "Facebook ValdarnoPCHelp: le domande più utili finiscono qui."]
    return []


def scegli_eventi(eventi, massimo=5):
    """Pochi e diversi: uno per categoria a turno, senza ripetere lo stesso titolo."""
    gruppi, visti = {}, set()
    for e in sorted(eventi, key=lambda e: not e["ora"]):
        if e["titolo"] not in visti:
            visti.add(e["titolo"])
            gruppi.setdefault(e["categoria"], []).append(e)
    scelti = []
    while any(gruppi.values()) and len(scelti) < massimo:
        for voci in gruppi.values():
            if voci and len(scelti) < massimo:
                scelti.append(voci.pop(0))
    return sorted(scelti, key=lambda e: (e["data"], e["ora"] or "99"))


def con_giorno(e):
    return f"{riga_evento(e)}\n{data_it(date.fromisoformat(e['data'])).capitalize()}"


def rubrica_weekend(oggi, eventi, gite, idea, farmacie):
    venerdi, domenica = oggi + timedelta(days=1), oggi + timedelta(days=3)
    parti = []
    scelti = scegli_eventi(eventi_tra(eventi, venerdi, domenica))
    if scelti:
        parti.append(blocco("📅 IN VALDARNO", ["\n\n".join(map(con_giorno, scelti)), ""],
                            [e["fonte"] for e in scelti]))
    vicine = [g for g in gite if date.fromisoformat(g["dal"]) <= domenica
              and date.fromisoformat(g["al"]) >= venerdi]
    # Prima quello che finisce presto, e mai due proposte nella stessa provincia.
    vicine = list({g["area"]: g for g in sorted(vicine, key=lambda g: g["al"], reverse=True)}
                  .values())[-2:]
    if vicine:
        parti.append(blocco("🚗 FUORI PORTA", ["\n\n".join(
            f"{g['emoji']} *{g['titolo']}*\n{g['quando']} · {g['luogo']}" for g in vicine), ""],
            [g["fonte"] for g in vicine]))
    if idea:
        parti.append(idea)
    dopo = scegli_eventi(eventi_tra(eventi, domenica + timedelta(days=1),
                                    oggi + timedelta(days=7)), 2)
    if dopo:
        parti.append(blocco("🔜 E IN SETTIMANA", ["\n\n".join(map(con_giorno, dopo)), ""],
                            [e["fonte"] for e in dopo]))
    if parti:
        parti.append("Controlla gli orari con gli organizzatori.")
    parti.append(blocco_farmacie(venerdi, domenica, farmacie))
    return ["🎉 *IL WEEKEND IN TASCA*\n"
            f"Da {data_it(venerdi)} a {data_it(domenica)}"] + parti


def rubrica_sabato(oggi, curiosita, sondaggi):
    """(messaggio da pubblicare, istruzioni per il sondaggio): esce uno dei due."""
    for c in curiosita:
        if c["sabato"] == oggi.isoformat():
            return ["🔎 *LO SAPEVI?*", f"*{c['titolo']}*\n{c['testo']}",
                    f"_Fonte: {c['fonte']}_ {c['link']}"], None
    for s in sondaggi:
        if s["sabato"] == oggi.isoformat():
            opzioni = "\n".join(f"- {o}" for o in s["opzioni"].split("|"))
            return [], (f"📊 SONDAGGIO DA CREARE NEL CANALE\nGraffetta > Sondaggio\n\n"
                        f"Domanda:\n{s['domanda']}\n\nRisposte:\n{opzioni}\n\n"
                        f"Per te, da non pubblicare: {s['dopo']}")
    return [], None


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


def blocco_idea(venerdi, idee, bel_tempo):
    """Un solo luogo: all'aperto se il tempo lo permette, altrimenti al chiuso."""
    settimana = {i["tipo"]: i for i in idee if i["venerdi"] == venerdi.isoformat()}
    i = (settimana.get("aperto") if bel_tempo else None) or settimana.get("chiuso")
    if not i:
        return None
    perche = ("🌤️ Il weekend si annuncia asciutto: si può stare fuori."
              if i["tipo"] == "aperto" else "🏛️ Al coperto, va bene con qualsiasi tempo.")
    return blocco("💡 UN'IDEA", [f"*{i['luogo']}*\n📍 {i['dove']}\n{i['perche']}",
                                f"ℹ️ {i['consiglio']}", perche], [i["fonte"]])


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


def promemoria(oggi, eventi, farmacie, tutte, problemi):
    """Appunti solo per chi gestisce il canale. None se non c'è niente da fare."""
    righe = []
    for e in eventi_tra(eventi, oggi, oggi + timedelta(days=5)):
        if not e["ora"]:
            righe.append(f"• Manca l'orario: {e['titolo']} ({e['data']}) {e['link']}")
    if oggi.weekday() in (2, 3):
        for f in farmacie:
            if f["verificare"] and f["dal"] <= (oggi + timedelta(days=4)).isoformat() \
                    and f["al"] >= oggi.isoformat():
                righe.append(f"• Farmacia {f['zona']}: {f['verificare']} {f['link']}")
        for zona in dict.fromkeys(f["zona"] for f in farmacie):
            fine = max(f["al"] for f in farmacie if f["zona"] == zona)
            if date.fromisoformat(fine) < oggi + timedelta(days=8):
                righe.append(f"• Turni farmacie {zona}: finiscono il {fine}")
    righe += [f"• {p}" for p in problemi]
    notizie = [f"• {titolo}\n  {nome}: {link}" for nome, voci in tutte.items()
               for titolo, link in voci
               if contiene(titolo, UTILI) and not contiene(titolo, ESCLUSE)][:5]
    if notizie:
        righe += ["", "NOTIZIE DI OGGI", "Se una cambia la giornata di chi legge, "
                  "pubblicala con testata e link."] + notizie
    return "\n".join(["DA CONTROLLARE (solo per te)", ""] + righe) if righe else None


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
    arg = ap.parse_args()
    adesso = datetime.now(ROMA)
    oggi = arg.data or adesso.date()
    domani, problemi, sondaggio = oggi + timedelta(days=1), [], None
    eventi, avvisi, scadenze, farmacie = map(
        leggi_csv, ("eventi.csv", "avvisi.csv", "scadenze.csv", "farmacie.csv"))
    try:
        meteo = allerta_meteo(domani, scarica(METEO_URL))
    except Exception as err:
        meteo = None
        problemi.append(f"Meteo: {err}")
    urgenti = avvisi_per(domani, avvisi, scadenze, farmacie, meteo)

    rubrica, giorno = [], oggi.weekday()
    if giorno == 0:
        rubrica = rubrica_scadenza(oggi, scadenze)
    elif giorno == 2:
        rubrica = rubrica_consiglio(oggi, leggi_csv("consigli.csv"))
    elif giorno == 3:
        try:
            bel_tempo = tempo_da_passeggiata(domani, scarica(METEO_WEEKEND_URL))
        except Exception as err:
            bel_tempo = False
            problemi.append(f"Meteo del weekend: {err}. Ho scelto un'idea al chiuso")
        idea = blocco_idea(domani, leggi_csv("idee.csv"), bel_tempo)
        rubrica = rubrica_weekend(oggi, eventi, leggi_csv("fuoriporta.csv"), idea, farmacie)
    elif giorno == 5:
        rubrica, sondaggio = rubrica_sabato(oggi, leggi_csv("curiosita.csv"),
                                            leggi_csv("sondaggi.csv"))
    if giorno in (0, 2, 5) and not rubrica and not sondaggio:
        problemi.append(f"Stasera manca il messaggio del {GIORNI[giorno]}: va aggiunto nei file")

    # Una sola uscita per sera: gli avvisi aprono il messaggio della rubrica.
    if urgenti and not rubrica:
        urgenti.insert(0, f"📲 *VALDARNO IN TASCA*\nPer domani, {data_it(domani)}")
    if urgenti or rubrica:
        invia("\n\n".join(urgenti + rubrica + [FIRMA]))
    if sondaggio:
        invia(sondaggio)
    appunti = promemoria(oggi, eventi, farmacie, raccogli(adesso, problemi), problemi)
    if appunti:
        invia(appunti)


if __name__ == "__main__":
    main()
