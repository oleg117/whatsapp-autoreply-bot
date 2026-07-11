"""Rule-based auto-reply engine driven by a YAML config."""
import re
import unicodedata
from pathlib import Path

import yaml


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"\s+", " ", text).strip()


class RuleEngine:
    def __init__(self, path: str | Path):
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        self.business_name: str = raw.get("business_name", "our business")
        self.fallback: str = (raw.get("fallback") or "Thanks for your message!").strip()
        self.ai_system_prompt: str = (raw.get("ai_system_prompt") or "").strip().format(
            business_name=self.business_name
        )
        self.rules: list[dict] = []
        for rule in raw.get("rules", []):
            self.rules.append(
                {
                    "name": rule.get("name", "unnamed"),
                    "keywords": [normalize(k) for k in rule.get("keywords", [])],
                    "patterns": [re.compile(p, re.IGNORECASE) for p in rule.get("patterns", [])],
                    "reply": (rule.get("reply") or "").strip(),
                }
            )

    def match(self, text: str) -> str | None:
        """Return the reply for the first matching rule, or None."""
        norm = normalize(text)
        for rule in self.rules:
            if any(kw in norm for kw in rule["keywords"]):
                return rule["reply"]
            if any(p.search(text) for p in rule["patterns"]):
                return rule["reply"]
        return None
