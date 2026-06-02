"""Webhook parsing tests."""
from __future__ import annotations

from app.api import webhooks
from app.config import Settings
from app.models import Channel, Direction, Lead, Message


def test_evolution_phone_prefers_whatsapp_jid_over_lid():
    data = {
        "key": {
            "remoteJid": "76472060530831@lid",
            "remoteJidAlt": "559391271984@s.whatsapp.net",
        }
    }

    assert webhooks._evolution_phone(data) == "559391271984"


def test_number_allowed_accepts_either_local_mobile_variant(monkeypatch):
    monkeypatch.setattr(
        webhooks,
        "settings",
        Settings(
            _env_file=None,
            whatsapp_allowed_numbers="5593991271984,559391271984",
        ),
    )

    assert webhooks._number_allowed("5593991271984") is True
    assert webhooks._number_allowed("559391271984") is True
    assert webhooks._number_allowed("5511999999999") is False


def test_evolution_from_me_requires_test_mode(monkeypatch):
    monkeypatch.setattr(
        webhooks,
        "settings",
        Settings(
            _env_file=None,
            whatsapp_test_mode=False,
            whatsapp_allowed_numbers="559391271984",
        ),
    )
    body = {
        "event": "messages.upsert",
        "data": {
            "key": {
                "fromMe": True,
                "remoteJidAlt": "559391271984@s.whatsapp.net",
            },
            "message": {"conversation": "Sim"},
        },
    }

    assert webhooks._receive_evolution(body, session=None) == {
        "status": "ignored",
        "reason": "from_me",
    }


def test_find_lead_by_phone_prefers_latest_outbound_whatsapp():
    lead_old = Lead(id=1, phone="+5593991271984")
    lead_new = Lead(id=2, phone="+5593991271984")
    last_whatsapp = Message(
        id=99,
        lead_id=1,
        direction=Direction.outbound,
        channel=Channel.whatsapp,
    )

    class Session:
        def scalars(self, _stmt):
            return [lead_new, lead_old]

        def scalar(self, _stmt):
            return last_whatsapp

    assert webhooks._find_lead_by_phone(Session(), "5593991271984") is lead_old
