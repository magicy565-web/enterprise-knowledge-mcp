from __future__ import annotations

import json
import re
from decimal import Decimal, localcontext
from functools import lru_cache
from importlib.resources import files
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class StandardField(BaseModel):
    field_id: str
    name: str
    aliases: list[str]
    type: Literal["quantity", "text"]
    units: list[str] = Field(default_factory=list)
    unit_conversions: dict[str, tuple[str, Decimal]] = Field(default_factory=dict)
    priority: Literal["high", "normal"]
    applicability: list[str]
    buyer_relevance: str
    evidence: list[str]
    reviewer: str
    refresh_on: str
    review_days: int = Field(gt=0)
    question: str
    question_zh: str
    evidence_required: Literal[True] = True
    human_verification: Literal[True] = True

    def parse(self, raw: str) -> str | dict[str, str]:
        raw = raw.strip()
        if not raw or len(raw) > 2000:
            raise ValueError("A nonempty value of at most 2000 characters is required")
        if self.type == "text":
            return raw
        match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(.+)", raw)
        if match:
            units = {u.casefold(): u for u in self.units}
            unit = units.get(match[2].strip().casefold())
            if unit:
                unit, multiplier = self.unit_conversions.get(unit, (unit, Decimal(1)))
                with localcontext() as ctx:
                    ctx.prec = len(match[1]) + len(str(multiplier)) + 1
                    amount = format(Decimal(match[1]) * multiplier, "f")
                if "." in amount:
                    amount = amount.rstrip("0").rstrip(".")
                return {"amount": amount, "unit": unit}
        raise ValueError(f"Expected a quantity in {', '.join(self.units)}")


class Pack(BaseModel):
    id: str
    version: str
    aliases: list[str]
    categories: dict[str, list[str]]
    applications: dict[str, list[str]]
    fields: list[StandardField]

    @model_validator(mode="after")
    def validate_fields(self) -> Pack:
        ids = set()
        for field in self.fields:
            if not field.field_id.startswith(self.id + ".") or field.field_id in ids:
                raise ValueError("Invalid or duplicate field ID")
            if (field.type == "quantity") != bool(field.units):
                raise ValueError("Quantity fields must specify accepted units")
            for source, (target, factor) in field.unit_conversions.items():
                if source not in field.units or target not in field.units or factor <= 0:
                    raise ValueError("Invalid quantity conversion")
            ids.add(field.field_id)
        return self


@lru_cache
def load_pack(key: str, version: str) -> Pack:
    directory = files("app.knowledge").joinpath("packs", key, f"{version}.json")
    pack = Pack.model_validate_json(directory.read_text(encoding="utf-8"))
    if (pack.id, pack.version) != (key, version):
        raise ValueError("Pack metadata must match its file location")
    return pack


@lru_cache
def active_packs() -> dict[str, Pack]:
    directory = files("app.knowledge").joinpath("packs")
    versions = json.loads(directory.joinpath("active.json").read_text(encoding="utf-8"))
    return {key: load_pack(key, version) for key, version in versions.items()}


def matched(text: str, aliases: list[str]) -> bool:
    for alias in aliases:
        pattern = re.escape(alias)
        if alias.isascii():
            pattern = rf"(?<![a-z0-9]){pattern}(?![a-z0-9])"
        if re.search(pattern, text, flags=re.IGNORECASE):
            return True
    return False


def identify(declared: str | None, text: str = "") -> Pack | None:
    packs = [pack for key, pack in active_packs().items() if key != "common"]
    if declared:
        candidates = [
            p for p in packs if declared.casefold() in {s.casefold() for s in [p.id, *p.aliases]}
        ]
    else:
        candidates = [
            p
            for p in packs
            if matched(text, [p.id, *p.aliases])
            or any(matched(text, labels) for labels in p.categories.values())
        ]
    return candidates[0] if len(candidates) == 1 else None


def fields_for(pack: Pack) -> dict[str, tuple[StandardField, str]]:
    return {f.field_id: (f, p.version) for p in (active_packs()["common"], pack) for f in p.fields}
