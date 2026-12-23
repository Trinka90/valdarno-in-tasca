# Valdarno in Tasca

Ogni sera prepara la bozza per il canale WhatsApp e te la manda su Telegram.
La pubblicazione sul canale resta a mano: WhatsApp non ha un'API ufficiale per i canali.

## Cosa ricevi

1. **Domani in Valdarno**: meteo, avvisi, eventi, farmacie. Da copiare nel canale.
2. **Che si fa?**: eventi da giovedì a domenica. Arriva il mercoledì sera.
3. **Da controllare**: orari mancanti e notizie locali utili, con il link. Solo per te.

## Attivazione

1. Su Telegram apri @BotFather, scrivi `/newbot` e conserva il token.
2. Scrivi un messaggio qualsiasi al tuo nuovo bot, altrimenti non può risponderti.
3. Il chat id è già in `.github/workflows/bozza.yml`.
4. Nel repo: Settings > Secrets and variables > Actions, e aggiungi
   `TELEGRAM_TOKEN`. Mai scriverlo nei file.
5. Actions > Bozza della sera > Run workflow per provare.

## Aggiornare i contenuti

- `eventi.csv`: una riga per evento. Data `AAAA-MM-GG`, ora `HH:MM` oppure vuota.
  Se un campo contiene una virgola, mettilo tra virgolette.
- `idee.csv`: per ogni venerdì un luogo `chiuso` e uno `aperto`. Il giovedì sera lo script guarda le previsioni e ne propone uno: quello all'aperto solo se il weekend è asciutto e mite e non ha piovuto nei giorni prima.
- `scadenze.csv`: tasse, domande e bandi. La domenica sera esce il riepilogo; il promemoria torna nel messaggio serale una settimana prima e la vigilia.
- `curiosita.csv`: una curiosità per ogni sabato. Arriva il venerdì sera.
- `sondaggi.csv`: domanda e risposte (separate da `|`). Arriva la sera prima del `giorno` indicato, da creare a mano nel canale.
- `fuoriporta.csv`: idee fuori dal Valdarno, dal giorno `dal` al giorno `al`. Esce il mercoledì sera.
- `farmacie.csv`: turni dai calendari ufficiali. Se la colonna `verificare` è piena, il turno
  non esce nel canale e compare solo in "Da controllare". Quando il calendario sta per finire arriva un avviso.
- `avvisi.csv`: scioperi, strade chiuse, scadenze. Compaiono dal giorno `dal` al giorno `al`.

## Regole

- Ogni riga ha una fonte. Se un dato non è confermato, non esce.
- Dei giornali escono solo titolo, testata e link: mai il testo degli articoli.
  Le liste `UTILI` ed `ESCLUSE` nello script decidono quali notizie passano.
- Meteo di Open-Meteo.com (CC BY 4.0), gratuito solo per uso non commerciale:
  prima di prendere sponsor, controlla le condizioni o cambia servizio.
