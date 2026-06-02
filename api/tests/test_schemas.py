from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas import LeadCreate


def _valid_payload(**overrides):
    payload = {
        "name": "Carlos Vinicios",
        "email": "carlos@empresa.com",
        "company": "Banco Atlas",
        "role": "CEO",
        "company_size": "1000-5000",
        "phone": "+5511900000000",
        "consent": True,
    }
    payload.update(overrides)
    return payload


def test_lead_create_accepts_com_br_email():
    lead = LeadCreate(**_valid_payload(email="carlos@empresa.com.br"))

    assert str(lead.email) == "carlos@empresa.com.br"


@pytest.mark.parametrize("email", ["carlos", "carlos@empresa", "carlos@empresa.io"])
def test_lead_create_requires_at_and_com_domain(email):
    with pytest.raises(ValidationError):
        LeadCreate(**_valid_payload(email=email))


def test_lead_create_requires_visible_fields_and_e164_phone():
    with pytest.raises(ValidationError):
        LeadCreate(**_valid_payload(company="", phone="11900000000"))
