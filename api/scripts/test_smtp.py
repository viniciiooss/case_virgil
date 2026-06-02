"""Send SMTP test messages.

Run from the api directory:

    python -m scripts.test_smtp
    python -m scripts.test_smtp --to voce@dominio.com --to outro@dominio.com
"""
from __future__ import annotations

import argparse

from app.adapters.channels import SMTPEmailAdapter
from app.config import settings


def _split_recipients(values: list[str] | None) -> list[str]:
    recipients: list[str] = []
    for value in values or []:
        for email in value.split(","):
            email = email.strip()
            if email and email not in recipients:
                recipients.append(email)
    return recipients


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--to",
        action="append",
        help="Recipient email. Repeat this option or pass comma-separated values.",
    )
    parser.add_argument("--subject", default="Teste SMTP - Vigil Funnel Agent")
    parser.add_argument(
        "--body",
        default="SMTP configurado e enviando pelo Vigil Funnel Agent.",
    )
    args = parser.parse_args()
    recipients = _split_recipients(args.to) or _split_recipients([settings.smtp_test_recipients])

    if not recipients:
        raise SystemExit("No recipients. Set SMTP_TEST_RECIPIENTS or pass --to.")

    print(
        "smtp -> "
        f"host={settings.smtp_host} port={settings.smtp_port} "
        f"tls={settings.smtp_use_tls} ssl={settings.smtp_use_ssl} "
        f"from={settings.email_from or settings.smtp_user or '(unset)'}"
    )

    adapter = SMTPEmailAdapter()
    failed: list[str] = []
    for recipient in recipients:
        result = adapter.send(
            to=recipient,
            subject=args.subject,
            body=args.body,
            meta={"source": "scripts.test_smtp"},
        )
        if result.ok:
            print(f"SMTP ok: {recipient} ({result.provider_id})")
        else:
            failed.append(f"{recipient} ({result.provider_id})")

    if failed:
        raise SystemExit(f"SMTP failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
