# Deploy su Railway — Guida completa

## Come funziona l'app

Ogni utente si autentica con il proprio account **Garmin Connect** — nessuna
registrazione separata, nessun database utenti.
Le credenziali Garmin vengono usate solo per il login e poi scartate; non
vengono mai scritte su disco o nei log.
I file PDF/Excel vengono generati in memoria (`io.BytesIO`) e inviati
direttamente al browser, senza toccare il filesystem.

---

## Prerequisiti

- Account GitHub con la cartella `garmin_intervals/` pushata
- Account Railway (free tier): https://railway.app

---

## 1. Prepara il repository GitHub

```bash
cd garmin_intervals
git init
git add .
git commit -m "initial commit"
gh repo create garmin-intervals --public --source=. --push
```

> Se `garmin_intervals/` è una sottocartella di un repo più grande, imposta
> il **Root Directory** nelle impostazioni del servizio Railway.

---

## 2. Crea il progetto su Railway

1. Vai su https://railway.app → **New Project**
2. Scegli **Deploy from GitHub repo**
3. Autorizza Railway e seleziona il repository
4. Railway rileva il `Procfile` e avvia il deploy automaticamente

---

## 3. Variabili d'ambiente obbligatorie

Nel pannello del servizio → tab **Variables** → aggiungi:

| Variabile | Valore | Note |
|-----------|--------|------|
| `SECRET_KEY` | stringa casuale ≥ 32 caratteri | protegge i cookie di sessione |

Genera una chiave sicura con:

```bash
openssl rand -hex 32
# oppure
python -c "import secrets; print(secrets.token_hex(32))"
```

**Senza `SECRET_KEY` l'app usa una chiave di default — va bene in locale,
non in produzione.**

---

## 4. Ottieni l'URL pubblico

Railway assegna automaticamente un dominio tipo:
`https://garmin-intervals-production.up.railway.app`

Visibile nel pannello → tab **Settings** → **Domains**.
Puoi collegare un dominio personalizzato dalla stessa sezione.

---

## 5. Verifica il deploy

- Apri l'URL → schermata di login
- Aprila dal cellulare → UI responsive mobile-first
- Clicca "Come funziona?" nel form di login per le istruzioni agli utenti
- Controlla i log in Railway → tab **Logs** per eventuali errori

---

## Test in locale

```bash
pip install -r requirements.txt
python app.py
# → http://localhost:5000

# oppure con gunicorn (più simile a Railway)
gunicorn app:app --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:5002
# → http://localhost:5002
```

---

## Architettura sessioni e concorrenza

L'app usa un **modello single-process, multi-thread**:

```
Procfile: --workers 1 --threads 4
```

Perché non `--workers 2`?
Il client Garmin (oggetto Python con una sessione OAuth attiva) non è
serializzabile, quindi non può essere condiviso tra processi tramite Redis.
Con `--threads 4` un singolo processo gestisce 4 richieste concorrenti
condividendo il dizionario sessioni in memoria — sicuro perché protetto da
`threading.Lock`. Per uso personale + amici (< 10 utenti contemporanei) è
più che sufficiente.

Le sessioni scadono automaticamente dopo **2 ore** di inattività.

### Rate limiting

Limite soft integrato: 20 richieste API per 10 secondi per IP.
Sufficiente per uso normale, blocca automatismi accidentali.

---

## Struttura del progetto

```
garmin_intervals/
├── app.py               ← Flask server (entry point)
├── templates/
│   └── index.html       ← UI single-page (login + lista + export)
├── Procfile             ← web: gunicorn ... --workers 1 --threads 4
├── runtime.txt          ← python-3.12.0
├── .gitignore
├── main.py              ← CLI (invariato)
├── auth.py              ← login CLI (invariato)
├── extractor.py         ← estrazione dati Garmin
├── export_pdf.py        ← export PDF in memoria (io.BytesIO)
├── export_excel.py      ← export Excel in memoria (io.BytesIO)
├── requirements.txt
└── README_DEPLOY.md     ← questa guida
```

---

## Note di sicurezza

- **Credenziali mai salvate**: usate solo per il login Garmin, poi scartate
- **Cookie firmati crittograficamente** con `SECRET_KEY` (Flask signed session)
- **HTTPS obbligatorio** su Railway (cookie `Secure` attivato automaticamente)
- **Filesystem non usato**: nessun PDF/Excel scritto su disco (Railway è effimero)
- **Log puliti**: nessuna credenziale stampata nei log
