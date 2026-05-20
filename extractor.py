"""
Estrazione attività e dati intervalli da Garmin Connect
"""

from datetime import datetime


def get_splits_for_activity(client, activity_id: int, activity_name: str) -> list:
    """Public wrapper — recupera gli splits di una singola attività (usato dalla web app)."""
    return _get_splits(client, activity_id, activity_name)


def get_activities_with_splits(client, n: int) -> list:
    """
    Recupera le ultime N attività con i relativi dati intervalli.
    Ritorna una lista di dizionari con info attività + splits.
    """
    attivita_risultato = []

    try:
        # Recupera le ultime N attività
        activities = client.get_activities(0, n)
    except Exception as e:
        print(f"❌ Errore nel recupero attività: {e}")
        return []

    for i, act in enumerate(activities):
        activity_id = act.get("activityId")
        activity_name = act.get("activityName", "Attività senza nome")
        activity_type = act.get("activityType", {}).get("typeKey", "unknown")
        start_time_raw = act.get("startTimeLocal", "")
        distance_m = act.get("distance", 0) or 0
        duration_s = act.get("duration", 0) or 0

        # Formatta data/ora
        try:
            dt = datetime.strptime(start_time_raw[:19], "%Y-%m-%dT%H:%M:%S")
            data_str = dt.strftime("%d/%m/%Y %H:%M")
        except Exception:
            data_str = start_time_raw or "Data sconosciuta"

        print(f"   [{i+1}/{n}] {activity_name} — {data_str}")

        # Recupera splits/intervalli
        splits = _get_splits(client, activity_id, activity_name)

        attivita_risultato.append({
            "id": activity_id,
            "nome": activity_name,
            "tipo": activity_type,
            "data": data_str,
            "distanza_km": round(distance_m / 1000, 2),
            "durata_s": duration_s,
            "splits": splits
        })

    return attivita_risultato


def _get_splits(client, activity_id: int, activity_name: str) -> list:
    """
    Recupera i dati degli intervalli per una singola attività.
    Prova prima get_activity_typed_splits, poi get_activity_splits come fallback.
    """
    raw_splits = None

    # Prova prima gli splits tipizzati (più dettagliati, come vedi in Garmin Connect)
    try:
        typed = client.get_activity_typed_splits(activity_id)
        if typed and isinstance(typed, list) and len(typed) > 0:
            raw_splits = typed
    except Exception:
        pass

    # Fallback agli splits standard
    if not raw_splits:
        try:
            standard = client.get_activity_splits(activity_id)
            if standard and isinstance(standard, dict):
                raw_splits = standard.get("lapDTOs") or standard.get("splits") or []
            elif standard and isinstance(standard, list):
                raw_splits = standard
        except Exception as e:
            print(f"      ⚠️  Nessun dato intervalli per '{activity_name}': {e}")
            return []

    return _parse_splits(raw_splits)


def _parse_splits(raw_splits: list) -> list:
    """
    Normalizza i dati raw degli splits nel formato standard per l'export.
    Gestisce sia il formato typed_splits che il formato laps standard.
    """
    splits = []

    for i, s in enumerate(raw_splits):
        # Determina tipo fase
        tipo = s.get("type", s.get("lapType", ""))
        if not tipo:
            tipo_raw = s.get("splitType", {})
            if isinstance(tipo_raw, dict):
                tipo = tipo_raw.get("typeKey", "")
            else:
                tipo = str(tipo_raw)

        # Mappa i tipi al formato leggibile
        tipo_label = _map_tipo(tipo)

        # Numero intervallo (solo per le fasi "Corsa"/"Run")
        intervallo_num = s.get("intervalOrder", s.get("lapIndex", i + 1))

        # Lap number
        lap_num = s.get("lap", s.get("lapIndex", i + 1))

        # Durata
        durata_s = s.get("duration", s.get("elapsedDuration", 0)) or 0
        durata_str = _seconds_to_mmss(durata_s)

        # Tempo cumulato
        tempo_cum_s = s.get("cumulativeDuration", s.get("elapsedTime", 0)) or 0
        tempo_cum_str = _seconds_to_mmss(tempo_cum_s)

        # Distanza
        dist_m = s.get("distance", 0) or 0
        dist_km = round(dist_m / 1000, 2)

        # Passo medio (averageSpeed in m/s → min/km)
        avg_speed = s.get("averageSpeed", 0) or 0
        passo_medio = _speed_to_pace(avg_speed)

        # PRP medio (maxSpeed in m/s → min/km)
        max_speed = s.get("maxSpeed", 0) or 0
        prp_medio = _speed_to_pace(max_speed)

        splits.append({
            "intervallo": intervallo_num,
            "tipo_fase": tipo_label,
            "lap": lap_num,
            "tempo": durata_str,
            "tempo_cumulato": tempo_cum_str,
            "distanza": dist_km,
            "passo_medio": passo_medio,
            "prp_medio": prp_medio,
        })

    return splits


def _map_tipo(tipo_raw: str) -> str:
    """Mappa i codici tipo Garmin a label leggibili."""
    mapping = {
        "run": "Corsa",
        "running": "Corsa",
        "active": "Corsa",
        "rest": "Recupero",
        "recovery": "Recupero",
        "warmup": "Riscaldamento",
        "cooldown": "Defaticamento",
        "interval": "Intervallo",
        "lap": "Lap",
    }
    chiave = tipo_raw.lower() if tipo_raw else ""
    for k, v in mapping.items():
        if k in chiave:
            return v
    return tipo_raw.capitalize() if tipo_raw else "—"


def _seconds_to_mmss(seconds: float) -> str:
    """Converte secondi in formato mm:ss o h:mm:ss."""
    if not seconds or seconds <= 0:
        return "0:00"
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def _speed_to_pace(speed_ms: float) -> str:
    """
    Converte velocità m/s in passo min/km (es: 4:47).
    Se speed = 0, ritorna '—'.
    """
    if not speed_ms or speed_ms <= 0:
        return "—"
    pace_s_per_km = 1000 / speed_ms
    m = int(pace_s_per_km // 60)
    s = int(pace_s_per_km % 60)
    return f"{m}:{s:02d}"
