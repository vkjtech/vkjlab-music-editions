# VKJLAB Music Editions

Catalogo pubblico e indipendente di **grammatica musicale originale** per
VKJLAB Studio. Non contiene il codice dell'app, progetti, registrazioni,
MIDI, sound pack, dati personali, credenziali o richieste a modelli AI.
È progettato per uso personale/non commerciale.

## Distribuzione

`music-edition.json` è il solo file che l'app scarica. Non richiede login.
Con un repository pubblico GitHub, l'URL diretto del file raw può essere
usato senza attivare alcun servizio di hosting supplementare. In alternativa
è disponibile GitHub Pages su un repository pubblico gratuito.

Dopo il primo push verificare HTTP 200, CORS e schema dall'URL effettivo
(e non soltanto dalla pagina GitHub). Attivare quell'URL esatto in
`updates/distribution.json` del repository **privato** VKJLAB. Il Mac
conserverà l'ultima edizione valida e non modificherà progetti esistenti.
Non pubblicare o modificare la visibilità del repository dell'app.

## Controllo settimanale

Il workflow usa GitHub Actions (runner standard pubblico); non sono previste
chiavi API, account AI, dipendenze Python a pagamento o server personali.
Legge i feed RSS pubblici di DJ Mag, Mixmag, MusicRadar e Attack Magazine.
Solo titolo, inizio del sommario e data vengono elaborati in memoria. I
contenuti integrali eventualmente presenti nel feed non sono utilizzati;
non vengono aperti gli articoli né scaricati audio, MIDI, immagini o suoni.
Nessun testo degli articoli viene ripubblicato. L'output è un piccolo insieme di parametri originali per
la sintesi e la generazione già presenti nell'app.

Una modifica automatica richiede:
- indicazione esplicita di una **tendenza produttiva**, non popolarità,
  una singola uscita, titolo di un brano, rassegna di festival o promozione;
- genere inequivocabile e descrittore musicale riconoscibile;
- due testate indipendenti, URL differenti, formulazioni non identiche,
  pubblicazioni recenti e successive all'edizione corrente;
- nessuna smentita o segnale contrastante, grammatica valida e copertura
  di tutti i profili mantenuta. Al massimo tre cambi per profilo/edizione.

Il publisher può estendere la copertura dagli 11 profili datati iniziali
fino a tutti e 26 gli stili supportati da Studio: per i 15 restanti usa
basi musicali originali compatibili con il generatore, non dati misurati.
Un profilo mancante entra nel catalogo soltanto se due fonti corroborano
una modifica concreta rispetto alla sua base.

I descrittori sono tradotti in elementi dell'engine (ritmica, risposta
melodica, armonia, lunghezza delle parti, timbri di sintesi). Non vengono
inventati BPM, misure o statistiche. Le regole di interpretazione sono
scelte editoriali VKJLAB e non dati analizzati dai brani. La procedura è
conservativa: potrebbe non trovare indizi utili per molte settimane. In
quel caso l'edizione **non cambia data né contenuto**, mentre il motore
continua a generare idee diverse grazie al seed indipendente. Una variazione
nell'arrangiare non equivale a una tendenza documentata.

`monitor.json` contiene solo esiti delle verifiche, data, riferimenti
pubblici e segnali enumerati, senza testo delle notizie. Conserva al massimo
200 segnali di massimo 70 giorni, per poter corroborare notizie pubblicate
in settimane diverse e documentare interruzioni o assenza di novità.
Non viene letto da VKJLAB.

## Verifica e gestione

- `python3 catalog.py --validate` controlla il catalogo locale.
- `python3 -m unittest discover -s tests -v` verifica il publisher senza
  rete: schema chiuso, sorgenti RSS/Atom, date, fonti indipendenti, contenuto
  non duplicato, negazioni, conflitti, guasti e aggiornamenti reali.
- `python3 catalog.py` esegue un controllo usando le fonti pubbliche.
- GitHub Actions → **Verify and refresh VKJLAB music editions** →
  **Run workflow** consente il primo controllo e la verifica dei permessi.
  I workflow programmati operano sul branch predefinito; nei repository
  pubblici inattivi possono essere disabilitati da GitHub.

I feed hanno disponibilità e condizioni proprie; se indisponibili o se
mancano due fonti leggibili, non pubblicare. Il sistema può essere esteso
con altre fonti pubbliche pertinenti, ma non deve aggirarne limitazioni.
È possibile proporre modifiche editoriali documentate direttamente al JSON
usando fonti autorevoli e la stessa validazione. Non richiede ChatGPT o
Apple Intelligence. Un futuro modello on-device potrà aiutare a leggere
rapporti, soltanto se verificato sul Mac, senza dipenderne.

GitHub Pages e runner standard pubblici sono disponibili gratuitamente
entro le condizioni correnti, non rappresentano una garanzia perpetua.
Se il feed non è più accessibile, Studio continua a funzionare offline e
può importare un'edizione JSON da qualsiasi distribuzione compatibile.

Le revisioni conservano la data di ogni profilo (`updated`), anche se
l'edizione globale cambia. La luminosità del synth e le frasi da 4 o 8
battute possono evolvere soltanto per segnali espliciti e corroborati.
Non si assegna una data nuova ai profili invariati.
