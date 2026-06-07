from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..http import HttpClient
from ..identity import IdentityCandidate
from ..models import EvidenceBundle, Fact, Identity, SourceRecord
from ..urls import source_id_for_url, validate_public_url


SEARCH_API = "https://www.wikidata.org/w/api.php"
class WikidataSource:
    def __init__(self, http: HttpClient | None = None):
        self.http = http or HttpClient()

    def search(self, name: str) -> list[IdentityCandidate]:
        try:
            payload = self.http.get_json(
                SEARCH_API,
                params={
                    "action": "wbsearchentities",
                    "search": name,
                    "language": "en",
                    "uselang": "en",
                    "type": "item",
                    "limit": 6,
                    "format": "json",
                    "origin": "*",
                },
            )
        except Exception:
            return []
        return [
            IdentityCandidate(
                name=item.get("label", ""),
                description=item.get("description", ""),
                wikidata_id=item.get("id"),
            )
            for item in payload.get("search", [])
            if item.get("label") and item.get("id")
        ]

    def collect(self, identity: Identity) -> EvidenceBundle:
        if not identity.wikidata_id:
            candidates = self.search(identity.resolved_name)
            exact = next(
                (
                    candidate
                    for candidate in candidates
                    if candidate.name.casefold() == identity.resolved_name.casefold()
                ),
                candidates[0] if candidates else None,
            )
            if not exact or not exact.wikidata_id:
                return EvidenceBundle(warnings=["No matching Wikidata entity was found."])
            identity.wikidata_id = exact.wikidata_id

        qid = identity.wikidata_id
        try:
            payload = self.http.get_json(
                SEARCH_API,
                params={
                    "action": "wbgetentities",
                    "ids": qid,
                    "props": "claims|labels|sitelinks",
                    "languages": "en",
                    "sitefilter": "enwiki",
                    "format": "json",
                    "origin": "*",
                },
            )
            entity = payload["entities"][qid]
        except Exception as exc:
            return EvidenceBundle(warnings=[f"Wikidata could not be retrieved: {exc}"])

        labels = self._related_labels(entity)
        facts: list[Fact] = []
        source_url = f"https://www.wikidata.org/wiki/{qid}"
        source_id = source_id_for_url(source_url)
        source = SourceRecord(
            id=source_id,
            title=f"{identity.resolved_name} - Wikidata",
            url=source_url,
            source_type="wikidata",
            retrieved_at=_now(),
            excerpt=(
                "Structured Wikidata statements used for founding date, headquarters, "
                "industry, leadership, and official website where available."
            ),
            publisher="Wikidata",
        )

        property_map = {
            "P571": ("founded", "Founded"),
            "P159": ("headquarters", "Headquarters"),
            "P452": ("industry", "Industry"),
        }
        for property_id, (key, label) in property_map.items():
            values = self._claim_values(entity, property_id, labels)
            if values:
                facts.append(Fact(key, label, "; ".join(values), [source_id]))

        executive = self._claim_values(entity, "P169", labels)
        founders = self._claim_values(entity, "P112", labels)
        leadership: list[str] = []
        if executive:
            leadership.append(f"Chief executive: {', '.join(executive)}")
        if founders:
            leadership.append(f"Founder(s): {', '.join(founders)}")
        if leadership:
            facts.append(
                Fact("leadership", "Leadership", "; ".join(leadership), [source_id])
            )

        websites = self._claim_values(entity, "P856", labels)
        website = None
        if websites:
            try:
                website = validate_public_url(websites[0])
                facts.append(Fact("website", "Website", website, [source_id]))
            except ValueError:
                website = None

        sitelink = entity.get("sitelinks", {}).get("enwiki", {})
        wikipedia_title = sitelink.get("title")
        return EvidenceBundle(
            facts=facts,
            sources=[source],
            website=website,
            wikipedia_title=wikipedia_title,
        )

    def _related_labels(self, entity: dict[str, Any]) -> dict[str, str]:
        ids: set[str] = set()
        for claims in entity.get("claims", {}).values():
            for claim in claims:
                value = (
                    claim.get("mainsnak", {})
                    .get("datavalue", {})
                    .get("value")
                )
                if isinstance(value, dict) and value.get("entity-type") == "item":
                    ids.add(value.get("id", ""))
        ids.discard("")
        if not ids:
            return {}
        try:
            payload = self.http.get_json(
                SEARCH_API,
                params={
                    "action": "wbgetentities",
                    "ids": "|".join(sorted(ids)),
                    "props": "labels",
                    "languages": "en",
                    "format": "json",
                    "origin": "*",
                },
            )
        except Exception:
            return {}
        return {
            qid: details.get("labels", {}).get("en", {}).get("value", qid)
            for qid, details in payload.get("entities", {}).items()
        }

    @staticmethod
    def _claim_values(
        entity: dict[str, Any], property_id: str, labels: dict[str, str]
    ) -> list[str]:
        values: list[str] = []
        for claim in entity.get("claims", {}).get(property_id, []):
            snak = claim.get("mainsnak", {})
            if snak.get("snaktype") != "value":
                continue
            value = snak.get("datavalue", {}).get("value")
            rendered = _render_value(value, labels)
            if rendered and rendered not in values:
                values.append(rendered)
        return values[:5]


def _render_value(value: Any, labels: dict[str, str]) -> str | None:
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return None
    if value.get("entity-type") == "item":
        qid = value.get("id")
        return labels.get(qid, qid)
    if "time" in value:
        raw = value["time"].lstrip("+")
        date = raw.split("T", 1)[0]
        precision = value.get("precision", 11)
        if precision <= 9:
            return date[:4]
        if precision == 10:
            return date[:7]
        return date
    if "text" in value:
        return value["text"]
    return None


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()
