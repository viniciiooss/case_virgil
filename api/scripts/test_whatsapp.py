"""Send a single WhatsApp test message through the configured provider.

Run from the api directory:

    python -m scripts.test_whatsapp --to +5593991271984
"""
from __future__ import annotations

import argparse

from app.adapters.channels import get_channel
from app.config import settings
from app.models import Channel


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--to", required=True)
    parser.add_argument("--body", default="Teste WhatsApp - Vigil Funnel Agent")
    args = parser.parse_args()

    print(f"whatsapp -> provider={settings.whatsapp_provider}")
    result = get_channel(Channel.whatsapp).send(
        to=args.to,
        subject="",
        body=args.body,
        meta={"source": "scripts.test_whatsapp"},
    )
    if not result.ok:
        raise SystemExit(f"WhatsApp failed: {result.provider_id}")

    print(f"WhatsApp ok: {result.provider_id}")


if __name__ == "__main__":
    main()
