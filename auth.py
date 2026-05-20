"""
Autenticazione Garmin Connect
"""

import garminconnect


def login_garmin(email: str, password: str):
    try:
        client = garminconnect.Garmin(
            email=email,
            password=password,
            prompt_mfa=_prompt_mfa,
        )
        client.login()
        return client

    except garminconnect.GarminConnectAuthenticationError:
        print("❌ Credenziali errate.")
        return None
    except garminconnect.GarminConnectTooManyRequestsError:
        print("❌ Troppi tentativi. Attendi qualche minuto e riprova.")
        return None
    except Exception as e:
        print(f"❌ Errore login: {e}")
        return None


def _prompt_mfa():
    return input("\nCodice MFA (autenticazione 2 fattori): ").strip()
