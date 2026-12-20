# Verifica TA · CCI

Strumento per verificare il **collegamento di un analizzatore di rete al punto di consegna**
(impianti con CCI, convenzione del generatore: **P > 0 immissione, P < 0 prelievo**).

Dai valori letti sull'analizzatore — potenza attiva P, potenza reattiva Q, tensioni
concatenate V12, V23, V31 e correnti I1, I2, I3 — calcola:

- la **potenza ideale a cosφ = 1** (√3 · V · I, cioè tensioni × correnti);
- se P e Q misurate sono **congruenti** con tensioni e correnti, cioè se il collegamento è corretto;
- in caso contrario, le **possibili cause** in ordine di probabilità: TA con polarità invertita
  (S1↔S2), TA scambiati di ingresso o spostati di una fase, voltmetriche scambiate,
  elemento di misura assente.

Cliccando su una causa si apre una scheda con: cosa significa, effetto sulle misure,
**come correggere i collegamenti** passo per passo (con le avvertenze di sicurezza sui
secondari dei TA), cosa verificare prima di intervenire e i valori attesi dopo la correzione.

Inserzioni supportate: **3 TA** (misuratore a 3 elementi) e **Aron con 2 TA** su L1 e L3
(la I2 calcolata dall'analizzatore, facoltativa, aiuta a riconoscere un TA invertito:
in quel caso vale circa √3 volte I1 e I3).

## Contenuto

| Cartella | Cosa contiene |
|---|---|
| `docs/` | **Web app** da usare nel browser (pubblicata con GitHub Pages), installabile e utilizzabile offline |
| `desktop/` | Programma per **Windows e Linux** (Python, interfaccia scura) e i file di avvio |
| `desktop/classica/` | Versione precedente con interfaccia tkinter (stessa logica di calcolo) |
| `android/release/` | **App Android** pronta da installare (`VerificaTA-CCI.apk`) |
| `android/app/` | Sorgenti dell'app Android (WebView; `assets/` è copiato da `docs/` da `build.sh`) |
| `android/build.sh` | Compilazione dell'APK senza Gradle (aapt2 + javac + d8 + apksigner) |

## Web app (browser, PC e telefono)

Indirizzo: **https://diegofreschi-ops.github.io/verifica-ta-cci/**
(attivo quando il repository è pubblico e GitHub Pages è attivato su `main` → cartella `/docs`).

- Funziona in qualsiasi browser recente, su PC, tablet e telefono. Il calcolo avviene
  tutto nel browser: i dati inseriti **non vengono inviati a nessun server**.
- **Tema scuro / chiaro** con il pulsante in alto a destra (la scelta viene ricordata).
- **Storico verifiche**: dopo il calcolo, *Salva nello storico* registra impianto, POD,
  tecnico, note, valori ed esito. Lo storico si può cercare, riaprire (i valori tornano
  nel modulo e la verifica viene ricalcolata), eliminare, **esportare e importare** in JSON.
  ⚠ Lo storico resta **solo nel browser del dispositivo** in cui è stato salvato:
  usare *Esporta* per un backup o per passarlo a un collega o su un altro dispositivo.
- **Verbale PDF / stampa**: genera un verbale A4 con dati della verifica, misure,
  grandezze calcolate, esito, controlli, cause (con la procedura di correzione completa
  per la più probabile) e spazio per la firma. Per il PDF scegliere *Salva come PDF*
  nella finestra di stampa.
- **Installabile e offline**: dal browser (pulsante *Installa* o menu → *Installa app* /
  *Aggiungi a schermata Home*) diventa un'app con icona propria; dopo la prima apertura
  funziona anche senza rete.
- Il sito è pubblico: chiunque abbia il link può usarlo (non contiene dati riservati).
- Quando si pubblica una nuova versione, aumentare `VERSIONE` in `docs/sw.js`.

Per provarla in locale: `cd docs && python3 -m http.server 8000` e aprire
http://localhost:8000.

## Desktop (Windows e Linux)

Serve solo **Python 3.8 o successivo**, nessuna libreria aggiuntiva.
L'interfaccia si apre in una finestra dedicata di Microsoft Edge (Windows) o
Chrome/Chromium/Edge/Brave (Linux); se non ci sono, nel browser predefinito.
Il programma termina da solo quando si chiude la finestra.

Tenere `verifica_collegamento_analizzatore.py` e il file di avvio nella stessa cartella.

**Windows** — doppio clic su `desktop/avvia_verifica.bat`.
Se Python manca: <https://www.python.org/downloads/> (spuntare "Add python.exe to PATH").

**Linux**

```bash
cd desktop
chmod +x avvia_verifica.sh
./avvia_verifica.sh               # avvia il programma
./avvia_verifica.sh --crea-icona  # aggiunge "Verifica TA CCI" al menu applicazioni
```

Opzioni dello script Python: `--browser` (apre nel browser predefinito),
`--non-aprire` (avvia solo il server locale e stampa l'indirizzo), `--porta N`.

## Android

Installare `android/release/VerificaTA-CCI.apk` sul telefono (Android 5.0 o successivo),
consentendo l'installazione da origini sconosciute. Funziona offline.
La versione 1.2 si installa sopra la 1.1 senza disinstallarla.

Dalla versione 1.2 l'app ha la **stessa interfaccia e le stesse funzioni della web app**
(storico verifiche con ricerca, esportazione e importazione, tema chiaro/scuro, verbale):
- **Verbale PDF / stampa** apre la stampa di Android: scegliere *Salva come PDF* o una stampante;
- **Esporta** chiede dove salvare il file JSON (Download, Drive…); **Importa** apre la scelta del file;
- il tasto **Indietro** chiude prima la finestra aperta (dettaglio causa, storico);
- lo storico resta nell'app (si perde disinstallandola: esportarlo prima).

L'interfaccia non è duplicata: `build.sh` copia i file da `docs/` in `android/app/assets/`
a ogni compilazione, quindi basta modificare la web app e ricompilare.

Per ricompilare:

```bash
cd android
ANDROID_HOME=/percorso/android-sdk KS_PASS=<password chiave> ./build.sh
```

La chiave di firma (`android/keystore/verifica-ta.jks`) **non è nel repository** (è esclusa
da `.gitignore`). Per pubblicare aggiornamenti che si installano sopra la versione esistente
va copiata nella cartella `android/keystore/` dall'archivio dei sorgenti originale; senza,
lo script ne crea una nuova e l'app va disinstallata prima di installare il nuovo APK.

## Modello di calcolo

Si assume un carico circa equilibrato come angolo (stesso φ sulle tre fasi). Per ogni
ipotesi di cablaggio (permutazioni di correnti e voltmetriche × TA con polarità invertita,
oppure un elemento che non misura) si calcola la potenza complessa che lo strumento
dovrebbe misurare e la si confronta con P + jQ: un'ipotesi è compatibile se il modulo
torna entro la tolleranza e il cosφ ricavato è realistico (≥ cosφ minimo impostato) e
coerente con il flusso atteso (immissione / prelievo / non noto).

La diagnosi usa i soli totali di P e Q: con carichi molto squilibrati o distorti è
indicativa, e alcuni errori diversi danno gli stessi valori (vengono elencati tutti).
Per conferma usare P/Q per fase e il diagramma vettoriale dell'analizzatore.

La logica è implementata due volte con risultati identici (verificato su casi casuali):
in Python (`desktop/verifica_collegamento_analizzatore.py`) e in JavaScript
(`android/app/assets/logic.js`).
