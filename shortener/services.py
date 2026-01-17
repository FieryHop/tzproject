from __future__ import annotations

import secrets
import string
from string import Template
from typing import Any

from django.db import transaction

from .models import CodeSequence, CodeTemplate


def _rand(n: int) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(n))


@transaction.atomic
def generate_code_from_template(template: CodeTemplate, template_data: dict[str, Any] | None) -> str:

    template_data = template_data or {}

    seq_obj, _ = CodeSequence.objects.select_for_update().get_or_create(
        template=template,
        defaults={"current": max(template.seq_start - 1, 0)},
    )

    seq_obj.current += 1
    seq_obj.save(update_fields=["current"])

    mapping: dict[str, Any] = {
        "seq": seq_obj.current,
        "rand": _rand(int(template.rand_len)),
        **template_data,
    }

    t = Template(template.template_text)
    code = t.safe_substitute(mapping).strip()

    if not code:
        raise ValueError("Generated code is empty")

    if len(code) > 32:
        raise ValueError("Generated code is too long (>32)")

    return code
