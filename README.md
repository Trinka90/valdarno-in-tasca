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
3. Ricava il tuo chat id (per esempio con @userinfobot).
4. Nel repo: Settings > Secrets and variables > Actions, e aggiungi
   `TELEGRAM_TOKEN` e `TELEGRAM_CHAT_ID`. Mai scriverli nei file.
5. Actions > Bozza della sera > Run workflow per provare.

## Aggiornare i contenuti

- `eventi.csv`: una riga per evento. Data `AAAA-MM-GG`, ora `HH:MM` oppure vuota.
  Se un campo contiene una virgola, mettilo tra virgolette.
- `avvisi.csv`: scioperi, strade chiuse, scadenze. Compaiono dal giorno `dal` al giorno `al`.

## Regole

- Ogni riga ha una fonte. Se un dato non è confermato, non esce.
- I feed dei giornali servono solo ad avvisarti: non copiare gli articoli.
- Meteo di Open-Meteo.com (CC BY 4.0), gratuito solo per uso non commerciale:
  prima di prendere sponsor, controlla le condizioni o cambia servizio.
