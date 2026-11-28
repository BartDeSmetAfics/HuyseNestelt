from django.conf import settings


def crm(request):
    waarschuwingen = []
    if settings.DATABASE_PROBLEEM:
        waarschuwingen.append(f"{settings.DATABASE_PROBLEEM} {settings.DATABASE_HINT}")
    elif settings.DATA_NIET_PERMANENT:
        waarschuwingen.append(
            "Er is geen permanente database gekoppeld: alle gegevens verdwijnen bij de volgende deploy. "
            "Koppel een PostgreSQL-database in Railway (zie Beveiliging)."
        )
    sessie = getattr(request, "session", None)
    return {
        "crm_ingelogd": getattr(request, "crm_ingelogd", False),
        "crm_naam": sessie.get("naam", "") if sessie is not None else "",
        "crm_testmodus": bool(settings.CRM_TESTWACHTWOORD),
        "crm_waarschuwingen": waarschuwingen,
    }
