"""Dükkân açma kodu. Siteyi işleten kişide durur; yabancılar sahte dükkân ekleyemesin diye."""
import os
import secrets

_generated = secrets.token_urlsafe(9)


def get() -> str:
    return os.environ.get("SETUP_CODE") or _generated


def announce() -> None:
    if not os.environ.get("SETUP_CODE"):
        print(f"\n>>> Dükkân açma kodu: {_generated}\n", flush=True)
