from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, StrictUndefined


def semver_key(version: str):
    return tuple(int(part) for part in version.split("."))


class PromptRegistry:
    def __init__(self, root: str | Path | None = None):
        self.root = Path(root) if root else Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(self.root))
        self.prompt_dir = self.root / "registry" / "prompts"
        self.entries: dict[str, dict[str, dict[str, Any]]] = {}
        self._load()

    def _load(self):
        for path in sorted(self.prompt_dir.glob("*.yaml")):
            entry = yaml.safe_load(path.read_text())
            pid = entry["id"]
            version = entry["version"]
            self.entries.setdefault(pid, {})[version] = entry

    def list(self):
        return [(pid, sorted(versions, key=semver_key)) for pid, versions in sorted(self.entries.items())]

    def get(self, prompt_id: str, version: str | None = None, model: str | None = None):
        if prompt_id not in self.entries:
            raise KeyError(f"Unknown prompt: {prompt_id}")
        versions = self.entries[prompt_id]
        if version is None:
            version = max(versions, key=semver_key)
        if version not in versions:
            raise KeyError(f"Unknown version {version} for {prompt_id}")
        entry = versions[version]
        return RenderedPrompt(entry, model=model, root=self.root)

    def static_text(self, prompt_id: str, version: str):
        rp = self.get(prompt_id, version)
        return "\n".join(
            str(rp.entry["partials"][k])
            for k in rp.entry.get("partials", {})
        ) + "\n" + yaml.safe_dump(rp.entry["template"], sort_keys=False)


class RenderedPrompt:
    def __init__(self, entry: dict, model: str | None, root: Path):
        self.entry = entry
        self.model = model
        self.root = root
        self.input_schema = self._load_schema(entry["input_schema"])
        self.output_schema = self._load_schema(entry["output_schema"])
        self.output_json_schema = json.dumps(
            self.output_schema.model_json_schema(), ensure_ascii=False, sort_keys=True
        )

    def _load_schema(self, dotted: str):
        module_name, class_name = dotted.rsplit(".", 1)
        module = importlib.import_module(module_name)
        return getattr(module, class_name)

    def render(self, variables: dict):
        env = Environment(undefined=StrictUndefined, keep_trailing_newline=True)
        rendered = {}
        for section, template in self.entry["template"].items():
            rendered[section] = env.from_string(template).render(
                **variables,
                output_json_schema=self.output_json_schema,
                **self.entry.get("partials", {}),
            )
        return rendered

    def model_variant(self, model: str | None = None):
        name = model or self.model
        return self.entry.get("model_variants", {}).get(name, {})


if __name__ == "__main__":
    registry = PromptRegistry()
    for prompt_id, versions in registry.list():
        print(prompt_id)
        for version in versions:
            entry = registry.get(prompt_id, version).entry
            print(f"  {version}: {entry['task_type']} -> {entry['owner']}")
