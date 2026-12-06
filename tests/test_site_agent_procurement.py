"""Regression checks for the site-agent consumer of reviewed company knowledge."""

import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

directory = Path(__file__).resolve().parents[1] / "integrations" / "site-agent"
spec = importlib.util.spec_from_file_location("procurement_preview", directory / "preview.py")
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)


def fact(amount="120", **scope):
    return {
        "field_id": preview.FIELD,
        "scope": {"product": "SIM-77", "color": "red", **scope},
        "value": {"amount": amount, "unit": "pairs"},
        "verified_revision": 3,
        "fact_id": str(uuid4()),
        "pack_version": "1.0.0",
    }


def test_exact_public_variant_only():
    company = str(uuid4())
    facts = [fact(color="blue"), fact(size="44"), fact(product="SIM-78")]
    result = {"company_id": company, "facts": facts}
    assert preview.select_fact(result, company, "SIM-77") is None
    facts.append(fact())
    picked = preview.select_fact(result, company, "SIM-77")
    assert picked["fact_id"] == facts[-1]["fact_id"] and picked["amount"] == "120"
    with pytest.raises(ValueError, match="company"):
        preview.select_fact(result, str(uuid4()), "SIM-77")
    facts.append(fact("240"))
    with pytest.raises(ValueError, match="Multiple"):
        preview.select_fact(result, company, "SIM-77")


@pytest.mark.parametrize(
    "bad", [{"amount": "120", "unit": "boxes"}, {"amount": "-2", "unit": "pairs"}]
)
def test_invalid_quantity_is_never_rendered(bad):
    company = str(uuid4())
    with pytest.raises(ValueError, match="whole-pair"):
        preview.select_fact(
            {"company_id": company, "facts": [{**fact(), "value": bad}]}, company, "SIM-77"
        )


def test_public_template_escapes_names_and_withholds_missing_fact():
    html = preview.render("A & B", 'SIM"77', None)
    assert "A &amp; B" in html and 'value="SIM&quot;77"' in html
    assert "起订量待确认" in html and "120 双" not in html


def test_binding_cannot_silently_drop_narrower_scope(tmp_path):
    path = tmp_path / "binding.json"
    path.write_text(
        json.dumps(
            {
                "company_id": str(uuid4()),
                "project_id": str(uuid4()),
                "factory": "sample",
                "product": "SIM-77",
                "color": "red",
                "field_id": preview.FIELD,
                "size": "44",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="exactly"):
        preview.read_binding(path)


class Client:
    def __init__(self, handler):
        self.handler = handler

    async def call_tool(self, name, args):
        return SimpleNamespace(isError=False, structuredContent=self.handler(name, args))


async def test_revision_and_retraction(tmp_path):
    project, company = str(uuid4()), str(uuid4())
    binding = {
        "project_id": project,
        "company_id": company,
        "factory": "模拟鞋厂",
        "field_id": preview.FIELD,
        "product": "SIM-77",
        "color": "red",
    }
    state = {"revision": 0, "stages": {}}
    pages = []
    result = {"company_id": company, "facts": [fact(), fact(color="blue")]}

    def site_tool(name, args):
        assert args["projectId"] == project
        if name == "getProject":
            return state
        assert args["expectedRevision"] == state["revision"]
        state["revision"] += 1
        if name == "importSiteSource":
            state["importedSource"] = {"threadId": args["threadId"]}
            public = tmp_path / project / args["directory"]
            assert sorted(p.name for p in public.iterdir()) == ["index.html"]
            pages.append((public / "index.html").read_bytes())
            return {"revision": state["revision"]}
        assert name == "buildPreview"
        return {
            "previewUrl": "http://127.0.0.1:30000/",
            "previewRevision": state["revision"],
            "sourceHash": "site-source-hash",
        }

    def knowledge_tool(name, args):
        assert (name, args) == ("query_verified_knowledge", {"field_id": "footwear.moq"})
        return result

    site, knowledge = Client(site_tool), Client(knowledge_tool)
    first = await preview.prepare(site, knowledge, binding, tmp_path)
    receipt = json.loads(Path(first["private_evidence"]).read_text(encoding="utf-8"))
    assert receipt["page_sha256"] == hashlib.sha256(pages[0]).hexdigest()
    assert receipt["fact"]["fact_id"] == result["facts"][0]["fact_id"]
    assert receipt["fact"]["fact_id"].encode() not in pages[0]
    assert "红色款 120 双起订" in pages[0].decode()
    result["facts"] = []
    await preview.prepare(site, knowledge, binding, tmp_path)
    assert "红色款起订量待确认" in pages[1].decode() and "120 双" not in pages[1].decode()
    with pytest.raises(ValueError, match="different site binding"):
        await preview.prepare(site, knowledge, {**binding, "product": "SIM-78"}, tmp_path)
