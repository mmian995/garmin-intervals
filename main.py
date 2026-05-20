"""
Garmin Connect - Estrazione Intervalli Attività
Uso: python main.py
"""

import sys
import getpass
from auth import login_garmin
from extractor import get_activities_with_splits
from export_pdf import export_pdf
from export_excel import export_excel


def main():
    print("=" * 55)
    print("   GARMIN INTERVALS EXTRACTOR")
    print("=" * 55)

    # --- Credenziali ---
    email = input("\nEmail Garmin Connect: ").strip()
    password = getpass.getpass("Password (nascosta): ")

    print("\nConnessione a Garmin Connect...")
    client = login_garmin(email, password)
    if not client:
        print("❌ Login fallito. Controlla email/password.")
        sys.exit(1)
    print("✅ Connesso!")

    # --- Quante attività ---
    while True:
        try:
            n = int(input("\nQuante ultime attività vuoi estrarre? "))
            if n < 1:
                raise ValueError
            break
        except ValueError:
            print("   Inserisci un numero intero > 0")

    # --- Formato output ---
    print("\nFormato output:")
    print("  [1] PDF  (default)")
    print("  [2] Excel")
    scelta = input("Scelta [1/2]: ").strip()
    formato = "excel" if scelta == "2" else "pdf"

    # --- Nome file output ---
    nome_default = f"garmin_intervalli_{n}attivita"
    nome_input = input(f"\nNome file output [{nome_default}]: ").strip()
    nome_file = nome_input if nome_input else nome_default

    # --- Estrazione dati ---
    print(f"\nEstrazione delle ultime {n} attività...")
    attivita = get_activities_with_splits(client, n)

    if not attivita:
        print("❌ Nessuna attività trovata o nessun dato intervalli disponibile.")
        sys.exit(1)

    trovate = len(attivita)
    print(f"✅ Trovate {trovate} attività con dati intervalli.")

    # --- Export ---
    if formato == "pdf":
        output_path = f"{nome_file}.pdf"
        export_pdf(attivita, output_path)
    else:
        output_path = f"{nome_file}.xlsx"
        export_excel(attivita, output_path)

    print(f"\n✅ File salvato: {output_path}")
    print("=" * 55)


if __name__ == "__main__":
    main()
