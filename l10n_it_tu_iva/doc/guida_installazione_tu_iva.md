# Passaggio al Testo unico IVA – Guida all'installazione e all'uso

**Modulo: Italia – Testo unico IVA (TU IVA)**, per OpenERP 6.1 · D.Lgs. 10/2026, dal 01/01/2027

A chi è rivolta: al commercialista, al responsabile contabile e a chi installa il modulo.

Le figure sono prese da un database di prova. I nomi delle imposte che vi compaiono sono esempi: nel proprio database possono essere diversi.

## 1. Cosa fa e cosa non fa

### Il problema

Dal 01/01/2027 i riferimenti normativi delle imposte, che vanno nel file XML della fattura elettronica, e i nomi delle imposte, che si leggono su fatture, registri IVA e liquidazione, devono citare il Testo unico IVA. Nei primi mesi del 2027 si continuano però a confermare e ristampare documenti del 2026: un solo testo non basta.

### La soluzione

- **L'imposta resta la stessa.** Non si creano imposte nuove, non si toccano conti, prodotti e anagrafiche.
- Ogni imposta convertita ha **due nomi** (fino al passaggio e dal passaggio) e una **tabella di riferimenti normativi, ciascuno con la data da cui vale**.
- Anche i **conti imposte**, cioè i nomi che si leggono in registri e liquidazione, hanno due nomi.
- La procedura **Converti imposte** propone nomi e riferimenti a partire da una **tabella di concordanza** di 403 righe fornita con il modulo. Il responsabile controlla, corregge e conferma.
- **I testi si fissano sul documento alla conferma.** Un XML del 2026 rigenerato nel 2027 riporta gli articoli del 2026.
- Fino al 31/03/2027 (data modificabile) una **finestra di verifica** mostra i riferimenti prima della conferma delle fatture cliente.

### Cosa NON fa

- **Non è un parere fiscale.** Le scelte dubbie spettano al commercialista (capitolo 8).
- **Non converte da solo ciò che non riconosce con certezza:** la riga resta non spuntata, con il motivo.
- **Non cambia la natura** delle imposte né alcun importo.
- **Non cambia le note delle posizioni fiscali.** Se una nota cita il DPR 633/72 continua a citarlo: va corretta a mano al momento del passaggio.
- **Non modifica i modelli di stampa** delle fatture e del DDT: eventuali norme scritte nel modello, nelle note o in testi fissi vanno controllate a parte.
- **Non controlla il paese dell'azienda:** la scheda TU IVA e la procedura compaiono anche su aziende non italiane, dove non vanno usate.
- **Non scrive annotazioni nella cronologia** di fatture e imposte. Il registro della conversione è nella scheda dell'imposta.

## 2. Prerequisiti e rilascio

### Prerequisiti

| Cosa serve | Note |
| --- | --- |
| OpenERP 6.1 con LibrERP | |
| `account`, `l10n_it_ade`, `l10n_it_account` | natura e riferimento normativo sono sull'imposta, scheda **Agenzia delle Entrate** |
| `l10n_it_fatturapa_out` | emissione della fattura elettronica (repository `didotech_61_ext`) |
| Moduli TU IVA | `l10n_it_tu_iva` e i tre ponti, nel repository `didotech_61_ext`, presente nell'`addons_path` |
| Azioni pianificate attive | vedi l'avviso più sotto |

### Rilascio

L'installazione va provata prima su una copia del database.

1. Fare una **copia di sicurezza** del database.
2. Portare il codice sul server e riavviare il servizio.
3. Aggiornare l'elenco dei moduli: **Configurazione › Moduli › Aggiorna Lista Moduli** (amministratore).
4. Installare:

```
openerp-server -c <file di configurazione> -d <database> \
    -i l10n_it_tu_iva --stop-after-init
```

5. Riavviare il servizio ed entrare in OpenERP.
6. Creare, se manca, l'**esercizio 2027** con i suoi periodi (**Contabilità › Configurazione**, voce **Anni fiscali**) prima di confermare la prima fattura del 2027, come ogni anno.

Aggiornamenti successivi: `-u l10n_it_tu_iva`.

> **Se si installa dopo il 1° gennaio 2027.** Le fatture del 2027 già confermate non hanno testi fissati: se si rigenera il loro XML dopo la conversione, escono con i testi del Testo unico. Conservare i PDF e gli XML già emessi.

### Moduli ponte: si installano da soli

| Se nel database c'è | si installa | Cosa fa |
| --- | --- | --- |
| `l10n_it_vat_registries` | `l10n_it_tu_iva_vat_registries` | nei registri IVA usa i nomi dei conti imposte validi all'inizio del periodo stampato |
| `account_vat_period_end_statement` | `l10n_it_tu_iva_vat_settlement` | lo stesso nella stampa della liquidazione IVA |
| `l10n_it_invoice_intra_cee` | `l10n_it_tu_iva_reverse_charge` | fa citare all'autofattura gli stessi articoli della fattura d'acquisto |

### Cosa crea l'installazione

- La **concordanza TU IVA** (403 righe) e i **riferimenti per natura** (21 righe), in sola lettura.
- Il menu **Contabilità › Configurazione › TU IVA**.
- La scheda **TU IVA** su azienda, imposte e fatture clienti e fornitori, e un riquadro sui conti imposte convertiti.
- Un'**azione pianificata giornaliera**, «TU IVA: texts of the taxes valid today», che alle 00:05 ora italiana (01:05 con l'ora legale) scrive su imposte e conti imposte convertiti il nome e il riferimento validi quel giorno.
- Per ogni azienda: data di passaggio 01/01/2027, fine verifica 31/03/2027, note di credito con «Stessi testi del documento d'origine».

> **Avviso importante.** L'azione pianificata deve poter girare: nel file di configurazione del server `max_cron_threads` non deve essere 0, e l'azione deve essere attiva. Se non gira, il 01/01/2027 nomi e riferimenti delle imposte restano quelli del 2026.

Per controllarla: **Configurazione › Configurazione**, cartella della pianificazione, **Azioni Programmate** (amministratore con «Vista estesa»).

### Cosa cambia per chi lavora

Finché non si lancia la conversione, nomi e riferimenti delle imposte restano quelli di prima. Cambiano subito:

- la scheda **TU IVA** sulle fatture, visibile a tutti;
- dal 01/01/2027 al 31/03/2027, la finestra di verifica confermando le fatture cliente con un riferimento normativo (paragrafo 5.4).

## 3. Configurazione, passo per passo

### 3.1 Scheda azienda

Chi può: l'amministratore, con il diritto di modificare le aziende.

Percorso: **Configurazione › Aziende › Aziende**, aprire l'azienda, scheda **TU IVA**.

| Campo | Significato | Valore iniziale |
| --- | --- | --- |
| **Data di passaggio al TU IVA** | Da questa data valgono i testi del Testo unico. Vuota: mai. | 01/01/2027 |
| **Verifica riferimenti TU fino al** | Fino a questa data si controllano le fatture cliente prima della conferma. Vuota: nessun controllo. | 31/03/2027 |
| **Note di credito su documenti precedenti** | **Stessi testi del documento d'origine** oppure **Testi TU**. | Stessi testi del documento d'origine |

Il sistema rifiuta:

- una fine verifica precedente alla data di passaggio;
- di posticipare o svuotare la data di passaggio oltre la data del primo documento confermato che usa già i testi TU.

### 3.2 Converti imposte

Chi può: chi ha il profilo **Manager** in **Contabilità & Finanza**.

Percorso: **Contabilità › Configurazione › TU IVA › Converti imposte**.

![Il menu TU IVA](img/01-menu-tu-iva.png)

La finestra si intitola **Converti imposte al TU IVA**. Lavora sull'azienda dell'utente (con più aziende, ripetere per ciascuna) e ha due schede: **Imposte** e **Conti imposte**. Vanno controllate entrambe.

![Scheda Imposte](img/02-conversione-imposte.png)

| Colonna | Significato |
| --- | --- |
| **Converti** | la spunta: solo le righe spuntate vengono convertite |
| **Nome di oggi**, **Riferimento di oggi** | i testi attuali |
| **Nome dal passaggio**, **Riferimento dal passaggio** | le proposte, modificabili |
| **Esito** | come è stato letto il testo: Rinumerato, Testo non riconosciuto, Proposta dalla natura… |
| **Da controllare** | il motivo per cui la riga richiede attenzione |

- Le righe **in rosso** hanno una segnalazione e non sono spuntate.
- Per modificare o spuntare una riga si fa clic sulla riga.
- La **X** a destra toglie la riga solo dall'elenco a video: l'imposta non viene cancellata.
- Compaiono anche le imposte archiviate, con la relativa segnalazione.
- Se l'azienda ha più lingue installate, i nomi vengono proposti anche per le altre lingue (per esempio italiano e inglese). A video si vede e si corregge il nome nella propria lingua. Dove per un'altra lingua non c'è una proposta affidabile, riceve il nome scritto a video se il nome di oggi cita una norma, altrimenti resta quello di oggi.

![Scheda Conti imposte](img/04-conversione-conti-imposte.png)

#### Le righe da decidere

| Segnalazione | Cosa fare |
| --- | --- |
| nome da scrivere a mano | Scrivere il **Nome dal passaggio**, controllare il riferimento, spuntare. |
| testo non riconosciuto | Scrivere il riferimento (e il nome) con il commercialista, oppure lasciare fuori la riga. |
| il riferimento dice N…, la natura dell'imposta è N… | Far decidere al commercialista quale è giusta. La natura si corregge sulla scheda dell'imposta. |
| lettera cambiata, abbinato a livello di comma o di articolo | Verificare comma e lettera proposti, poi spuntare. |
| il nome cita l'art. …, il riferimento l'art. … | Controllare nome e riferimento. |
| in scadenza | La riga non si può spuntare: si decide dopo la legge di bilancio 2027. In caso di proroga serve un aggiornamento del modulo; fino ad allora non cambiare il **Riferimento legislativo** dell'imposta (vedi l'avviso sotto). |
| imposta di acquisto senza riferimento: cambia solo il nome | Controllare il nome proposto. |

> **Imposte in scadenza: non cambiare il Riferimento legislativo.** Finché un'imposta non è convertita, le fatture confermate prima dell'installazione del modulo non hanno testi fissati: il loro XML, se rigenerato, riporta il riferimento che l'imposta ha in quel momento. Cambiandolo, una fattura del 2026 citerebbe la norma nuova.

#### Esportare le segnalazioni

Premere **Esporta le segnalazioni**, poi **Salva come**: si ottiene il file `segnalazioni_tu_iva.csv` (separatore punto e virgola), con le righe escluse e il motivo, da portare al commercialista. Si apre con un foglio di calcolo.

![File delle segnalazioni](img/05-esporta-segnalazioni.png)

#### Convertire

Premere **Converti le righe spuntate**, in fondo alla finestra. La conversione parte subito, senza ulteriore richiesta di conferma.

![Pulsanti in fondo alla finestra](img/03-conversione-pulsanti.png)

Il sistema non procede se:

- non c'è nessuna riga spuntata;
- un'imposta spuntata non ha il riferimento dal passaggio (tranne le imposte di acquisto senza riferimento);
- un nome di oggi cita una norma e manca il nome dal passaggio;
- due imposte, o due conti imposte, avrebbero lo stesso nome.

Al termine si apre l'elenco **Imposte convertite**: fino al passaggio mostra ancora i nomi del 2026, quelli nuovi si leggono nella scheda **TU IVA** di ogni imposta. I conti imposte convertiti non sono in questo elenco. La procedura si può rilanciare per le righe rimaste.

### 3.3 Scheda dell'imposta

Percorso: **Contabilità › Configurazione › Contabilità generale › Imposte › Imposte**, aprire l'imposta, scheda **TU IVA**.

![Scheda TU IVA dell'imposta](img/06-scheda-imposta.png)

Si leggono i due nomi, la riga di concordanza usata, i **Riferimenti normativi** con la data da cui valgono e il **Registro della conversione**.

- Il Manager può correggere i nomi e aggiungere un riferimento con una data diversa (per esempio se la norma cambia di nuovo). Vale solo per le imposte convertite: per quelle in scadenza vedi 3.2.
- Un riferimento già usato da documenti confermati, anche prima dell'installazione, non si modifica né si cancella: se ne aggiunge uno con una data successiva all'ultimo di quei documenti.
- Un'imposta già usata da documenti confermati con i testi fissati non si elimina: si archivia.
- Sulle imposte convertite il **Riferimento legislativo** della scheda **Agenzia delle Entrate** è in sola lettura.
- Cambiando il **Nome imposta** di un'imposta convertita si cambia il nome valido oggi.

I nomi dei conti imposte si correggono sulla loro scheda, riquadro **TU IVA** (menu **Contabilità › Configurazione › Contabilità generale › Imposte**, voce **Conti Imposte** o **Codici Imposte**).

### 3.4 Concordanza e riferimenti per natura

Nel menu **TU IVA**, **Concordanza TU IVA** e **Riferimenti per natura** sono tabelle di consultazione. Nella concordanza i filtri isolano le righe da controllare e quelle in scadenza al 31/12/2026.

## 4. Diritti

| Chi | Cosa può fare |
| --- | --- |
| Amministratore | scheda azienda, installazione, azioni programmate |
| Manager di Contabilità & Finanza | menu TU IVA, conversione, nomi e riferimenti delle imposte |
| Chi fattura | scheda TU IVA della fattura, finestra di verifica |

Il modulo non crea nuovi gruppi. I testi fissati su un documento confermato non si modificano a mano.

## 5. Uso quotidiano

### 5.1 Fatture prima e dopo il passaggio

Si lavora come sempre, con le stesse imposte.

- Fattura con data **fino al 31/12/2026**: nomi e riferimenti del 2026.
- Fattura con data **dal 01/01/2027**: nomi e riferimenti del Testo unico.
- Senza data fattura vale il giorno della conferma.

### 5.2 Operazione effettuata prima del passaggio

Serve per una fattura datata dal 2027 che riguarda un'operazione del 2026, quando il commercialista chiede di mantenere i testi del 2026. Sulla fattura in bozza, scheda **TU IVA**:

1. Spuntare **Operazione effettuata prima del passaggio**.
2. Compilare **Data di effettuazione**, precedente alla data di passaggio.
3. Salvare e confermare.

Dopo la conferma la scelta non si cambia.

### 5.3 Note di credito

Creando la nota di credito dalla fattura, il campo **Documento stornato** si compila da solo. Per una nota di credito inserita a mano, sceglierlo nella scheda **TU IVA**: senza, valgono i testi della data della nota di credito.

### 5.4 Finestra di verifica

Compare premendo **Valida / Emetti** su una fattura o nota di credito **cliente**, oppure **Approva** nell'elenco, quando:

- la data cade tra il passaggio e la data di fine verifica;
- almeno un'imposta ha natura e riferimento normativo.

![Verifica riferimenti TU](img/07-verifica-riferimenti.png)

Per ogni riga si leggono cliente, documento d'origine, totale, data, imposta, **Riferimento nell'XML** e **Motivo**: Riferimento normativo presente, Riferimento vecchio senza riga TU, Riferimento in scadenza al 31/12/2026, Nota di credito a cavallo, Testi 2026 mantenuti. Le righe **in rosso** (riferimento vecchio o in scadenza) vanno controllate con particolare attenzione.

- **Riferimenti controllati: conferma**: la fattura viene confermata; restano registrati chi ha controllato e quando.
- **Indietro**: la fattura resta in bozza.

La finestra compare anche con la conferma di più bozze dall'elenco. **Non compare** sulle fatture fornitore, sulle autofatture create automaticamente e quando la nota di credito si crea con **Annulla** o **Modifica**, che la confermano da sole.

Può mancare anche su una fattura cliente in bozza aperta da un collegamento in un altro documento: in quel caso OpenERP può usare la maschera dei fornitori (si legge **Fornitore** al posto di **Cliente**). I testi fissati sono comunque quelli giusti per la data, ma nessuno li ha controllati: per vedere la finestra, confermare la fattura dal menu **Fatture Clienti**.

### 5.5 Testi fissati sulla fattura confermata

Alla conferma nomi e riferimenti vengono **fissati** sul documento, nella lingua del cliente o fornitore. Si leggono nella scheda **TU IVA**, tabella **Testi fiscali**, insieme alla **Data dei testi fiscali**.

![Testi fissati](img/08-fattura-testi-fissati.png)

L'XML (**Genera E-Fattura**) riporta il riferimento fissato, anche se generato o rigenerato in seguito. Il riferimento ha al massimo 100 caratteri.

### 5.6 Reverse charge (autofatture)

L'autofattura ha come data la **data di registrazione** della fattura d'acquisto, ma cita gli stessi articoli dell'acquisto. **Un acquisto di dicembre 2026 registrato a gennaio 2027 produce quindi un'autofattura con i testi del 2026.** Lo stesso vale per la nota di credito che mantiene i testi di un acquisto del 2026.

Sull'autofattura si legge **Operazione effettuata prima del passaggio** già spuntata, con la data da cui vengono i testi. Se l'acquisto ha data 2027 ma l'operazione è del 2026, la spunta si mette sulla fattura d'acquisto prima di confermarla.

### 5.7 Registri IVA e liquidazione

Usano i nomi dei conti imposte validi all'inizio del periodo stampato: il registro di dicembre 2026, ristampato nel 2027, ha i nomi del 2026. Se si stampano insieme periodi a cavallo del passaggio valgono i nomi del primo periodo, senza avviso: conviene stampare i due anni separatamente.

## 6. Prova dopo l'installazione

Su una copia del database:

1. Convertire le imposte e aprire un'imposta convertita: la scheda **TU IVA** mostra i due nomi e i due riferimenti.
2. Creare una fattura cliente di prova con data 2027: confermando compare la finestra di verifica con il riferimento del Testo unico.
3. Confermare e controllare la tabella **Testi fiscali**, poi generare l'XML e leggere il riferimento.
4. Generare l'XML di una fattura del 2026: deve citare le norme di prima.
5. Stampare un registro IVA di un periodo 2026.

In produzione, il 01/01/2027, aprire un'imposta convertita: il **Nome imposta** deve essere quello del Testo unico. Se non lo è, controllare l'azione programmata.

## 7. Spegnere o disinstallare

### Spegnere (consigliato)

Sulla scheda azienda, svuotare **Data di passaggio al TU IVA** e **Verifica riferimenti TU fino al**. Nomi e riferimenti tornano quelli di prima e il controllo si disattiva. La conversione resta memorizzata: rimettendo la data si riattiva. I riferimenti aggiunti a mano con una data propria continuano invece a valere. Non è possibile se ci sono già documenti confermati con i testi TU.

### Disinstallare: sconsigliato

La disinstallazione in OpenERP 6.1 è indicata dal sistema stesso come sperimentale. Dopo una conversione può non riuscire, perché le imposte restano collegate alle righe di concordanza, e lasciare il database in uno stato da ripristinare. Per tornare indietro:

- **subito dopo l'installazione o la conversione:** ripristinare la copia di sicurezza;
- **a lavoro già proseguito:** spegnere il modulo come sopra.

Anche quando la disinstallazione riesce, restano nel database:

- i nomi e i riferimenti di imposte e conti imposte **come sono in quel momento** (dopo il passaggio, quelli del Testo unico);
- i nomi già scritti sulle righe imposta delle fatture e sulle registrazioni;
- i dati aggiunti dal modulo (nomi prima e dopo, testi fissati, riferimenti datati), non più visibili né usati: gli XML rigenerati usano il riferimento attuale dell'imposta;
- l'**azione programmata** giornaliera, da disattivare a mano.

I tre moduli ponte vanno disinstallati prima del modulo principale.

## 8. Punti da decidere con il commercialista

- Le righe non convertite, dal file delle segnalazioni.
- Note di credito del 2027 su fatture del 2026: testi d'origine o Testo unico.
- Fatture del 2027 per operazioni del 2026, comprese differite e autofatture.
- Norme in scadenza al 31/12/2026.
- Imposte da archiviare: solo quando non serve più rigenerare XML vecchi, perché per un'imposta archiviata la generazione dà errore.
- Note delle posizioni fiscali e testi fissi nelle stampe che citano il DPR 633/72.

---

Versione modulo: 6.1.1.0.0

Aggiornato il: 29/12/2026
