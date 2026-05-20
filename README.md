# Garmin Intervals Extractor

Estrae i dati degli intervalli dalle tue attività Garmin Connect
e li esporta in PDF (default) o Excel.

---

## Setup iniziale (una volta sola)

### 1. Apri il terminale in VS Code
Menu → Terminal → New Terminal

### 2. Crea un ambiente virtuale Python
```
python -m venv venv
```

### 3. Attivalo
**Windows:**
```
venv\Scripts\activate
```
**Mac/Linux:**
```
source venv/bin/activate
```

Dovresti vedere `(venv)` all'inizio della riga del terminale.

### 4. Installa le dipendenze
```
pip install -r requirements.txt
```

---

## Uso

```
python main.py
```

Lo script ti chiederà:
1. **Email** Garmin Connect
2. **Password** (non visibile mentre scrivi — è normale)
3. **Quante attività** estrarre (es. 5)
4. **Formato**: 1 = PDF (default), 2 = Excel
5. **Nome file** (premi Invio per usare quello suggerito)

---

## Output

**PDF** → una pagina per attività con la tabella degli intervalli
**Excel** → un foglio per attività

Il file viene salvato nella cartella dello script.

---

## Note

- Se hai la **verifica in 2 passi (MFA)** attiva su Garmin, lo script
  ti chiederà il codice OTP
- Garmin può rallentare le richieste se ne fai troppe di fila:
  se ricevi errore "Too Many Requests", aspetta 15-20 minuti
- Le credenziali non vengono salvate da nessuna parte

---

## Struttura file

```
garmin_intervals/
├── main.py          → punto di ingresso, gestisce il flusso
├── auth.py          → login Garmin Connect
├── extractor.py     → recupera attività e splits via API
├── export_pdf.py    → genera il PDF con reportlab
├── export_excel.py  → genera l'Excel con openpyxl
├── requirements.txt → dipendenze Python
└── README.md        → questo file
```
