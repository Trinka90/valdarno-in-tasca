# Valdarno in Tasca

Prepara i messaggi del canale WhatsApp e te li manda su Telegram alle 19:17 circa.
La pubblicazione resta a mano: WhatsApp non ha un'API ufficiale per i canali.

## La settimana

| Sera | Messaggio | File |
|---|---|---|
| Lunedì | Da non dimenticare | `scadenze.csv` |
| Mercoledì | Il consiglio digitale | `consigli.csv` |
| Giovedì | Il weekend in tasca | `eventi.csv`, `fuoriporta.csv`, `idee.csv`, `farmacie.csv` |
| Sabato | Curiosità o sondaggio | `curiosita.csv`, `sondaggi.csv` |
| Quando serve | Avvisi per domani | `avvisi.csv`, meteo forte, scadenze, farmacie nei festivi |

"Da controllare" è solo per te e arriva quando c'è qualcosa da sistemare.

## Attivazione

1. Su Telegram apri @BotFather, scrivi `/newbot` e conserva il token.
2. Scrivi un messaggio qualsiasi al tuo nuovo bot, altrimenti non può risponderti.
3. Il chat id è già in `.github/workflows/bozza.yml`.
4. Nel repo: Settings > Secrets and variables > Actions, e aggiungi
   `TELEGRAM_TOKEN`. Mai scriverlo nei file.
5. Actions > Bozza della sera > Run workflow per provare.

## Aggiornare i contenuti

Date `AAAA-MM-GG`. Se un campo contiene una virgola, mettilo tra virgolette.

- `scadenze.csv`: `esce` è il lunedì in cui se ne parla, `data` l'ultimo giorno utile (il canale
  lo ricorda la sera prima). Con `esce` vuoto la riga resta di scorta e non esce.
- `consigli.csv`: uno per mercoledì, `passi` separati da `|`.
- `eventi.csv`: `ora` `HH:MM` oppure vuota. Ne escono al massimo 5 per weekend.
- `fuoriporta.csv`: idee fuori dal Valdarno, valide da `dal` a `al`. Ne escono 2.
- `idee.csv`: per ogni venerdì un luogo `chiuso` e uno `aperto`: quello all'aperto esce solo se
  il tempo è asciutto e mite.
- `curiosita.csv` e `sondaggi.csv`: un sabato per uno.
- `farmacie.csv`: turni dai calendari ufficiali. Se `verificare` è piena, il turno non esce.
- `avvisi.csv`: `dal` è il giorno in cui serve saperlo. Esce la sera prima.

`python prova.py` controlla i file e simula le prossime quattro settimane.

## Regole

- Il canale parla con il "noi" (è di ValdarnoPCHelp) e dà del tu a chi legge.
- Ogni riga ha una fonte. Se un dato non è confermato, non esce.
- Dei giornali escono solo titolo, testata e link: mai il testo degli articoli.
  Le liste `UTILI` ed `ESCLUSE` nello script decidono quali notizie passano.
- Meteo di Open-Meteo.com (CC BY 4.0), gratuito solo per uso non commerciale:
  prima di prendere sponsor, controlla le condizioni o cambia servizio.
