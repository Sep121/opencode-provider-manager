"""Headless test suite for OpenCode Provider Manager.

Run with:  python -m unittest -v test_config
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

import config_manager as cm
import provider_builder as pb
import validators as v

EXISTING_CONFIG = {
    "$schema": "https://opencode.ai/config.json",
    "model": "existing/keep-me",
    "agent": {"build": {"model": "existing/keep-me", "prompt": "be nice"}},
    "permission": {"edit": "ask"},
    "plugin": ["some-plugin"],
    "providers": {
        "other": {
            "name": "Other",
            "package": "@ai-sdk/openai-compatible",
            "settings": {"baseURL": "https://other.example/v1", "apiKey": "sk-other"},
            "models": {"m1": {"name": "M1"}},
        }
    },
}


def sample_entry(provider_id="manageit", auth=pb.AUTH_BEARER, models=None, key="sk-test",
                 api_shape=pb.API_CHAT):
    return pb.build_provider_entry(
        provider_id=provider_id,
        display_name="ManageIt API",
        base_url="https://ai.manageit.dev/api/v1",
        api_key=key,
        auth_method=auth,
        models=models or [("Nemotron 3.5 Lightning Free", "manageit/nemotron-3.5-lightning:free")],
        api_shape=api_shape,
    )


class TempDirTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.path = self.dir / "opencode.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, data) -> None:
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")


class TestProviderBuilder(unittest.TestCase):
    def test_bearer_header(self):
        headers = pb.build_auth_headers("sk-123", pb.AUTH_BEARER)
        self.assertEqual(headers, {"Authorization": "Bearer sk-123"})

    def test_x_api_key_header(self):
        headers = pb.build_auth_headers("sk-123", pb.AUTH_X_API_KEY)
        self.assertEqual(headers, {"x-api-key": "sk-123"})

    def test_custom_header(self):
        headers = pb.build_auth_headers("tok", pb.AUTH_CUSTOM, "X-Token")
        self.assertEqual(headers, {"X-Token": "tok"})

    def test_custom_header_requires_name(self):
        with self.assertRaises(ValueError):
            pb.build_auth_headers("tok", pb.AUTH_CUSTOM, "  ")

    def test_model_key_derivation(self):
        self.assertEqual(
            pb.derive_model_key("manageit/nemotron-3.5-lightning:free", "manageit"),
            "nemotron-3.5-lightning:free",
        )
        self.assertEqual(pb.derive_model_key("qwen3.8-27b", "manageit"), "qwen3.8-27b")

    def test_provider_entry_shape(self):
        entry = sample_entry()
        self.assertEqual(entry["package"], "@ai-sdk/openai-compatible")
        self.assertEqual(entry["name"], "ManageIt API")
        self.assertEqual(entry["settings"]["baseURL"], "https://ai.manageit.dev/api/v1")
        self.assertEqual(entry["headers"]["Authorization"], "Bearer sk-test")
        model = entry["models"]["nemotron-3.5-lightning:free"]
        self.assertEqual(model["modelID"], "manageit/nemotron-3.5-lightning:free")
        self.assertEqual(model["name"], "Nemotron 3.5 Lightning Free")

    def test_model_keys_stay_unique(self):
        entries = pb.build_model_entries(
            [("A", "prov/x/y"), ("B", "prov/y")], "prov"
        )
        self.assertEqual(len(entries), 2)

    def test_unicode_model_names(self):
        entry = pb.build_model_entries([("模型 一", "p/model-1")], "p")
        self.assertEqual(entry["model-1"]["name"], "模型 一")

    def test_mask_hides_key(self):
        entry = sample_entry(key="supersecretkey12345")
        masked = pb.dumps({"providers": {"manageit": entry}}, mask=True)
        self.assertNotIn("supersecretkey12345", masked)
        self.assertIn("Authorization", masked)


class TestValidators(unittest.TestCase):
    def test_provider_id(self):
        self.assertIsNone(v.validate_provider_id("manageit"))
        self.assertIsNotNone(v.validate_provider_id(""))
        self.assertIsNotNone(v.validate_provider_id("bad/id"))
        self.assertIsNotNone(v.validate_provider_id("has space"))

    def test_url(self):
        self.assertIsNone(v.validate_url("https://api.example.com/v1"))
        self.assertIsNone(v.validate_url("http://localhost:8080/v1"))
        self.assertIsNotNone(v.validate_url("ftp://x"))
        self.assertIsNotNone(v.validate_url("example.com"))
        self.assertIsNotNone(v.validate_url(""))

    def test_duplicate_model_ids(self):
        errors = v.validate_models([("A", "dup/id"), ("B", "dup/id")])
        self.assertTrue(any("Duplicate" in e for e in errors))

    def test_model_count_limits(self):
        thirty = [(f"M{i}", f"p/m{i}") for i in range(30)]
        self.assertEqual(v.validate_models(thirty), [])
        thirty_one = thirty + [("M31", "p/m31")]
        self.assertTrue(any("maximum is 30" in e for e in v.validate_models(thirty_one)))

    def test_header_name(self):
        self.assertIsNone(v.validate_header_name("X-Custom-Key"))
        self.assertIsNotNone(v.validate_header_name("bad header"))
        self.assertIsNotNone(v.validate_header_name(""))


class TestConfigManager(TempDirTest):
    def test_add_to_empty_config(self):
        config = cm.read_config(self.path)
        result = cm.merge_provider(config, "manageit", sample_entry())
        cm.save_config(self.path, result.config)

        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(saved["$schema"], cm.SCHEMA_URL)
        self.assertIn("manageit", saved["providers"])
        self.assertFalse(result.replaced_existing)

    def test_add_preserves_existing_providers_and_agents(self):
        self.write(EXISTING_CONFIG)
        config = cm.read_config(self.path)
        result = cm.merge_provider(config, "manageit", sample_entry())
        cm.save_config(self.path, result.config)

        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(saved["providers"]["other"], EXISTING_CONFIG["providers"]["other"])
        self.assertEqual(saved["agent"], EXISTING_CONFIG["agent"])
        self.assertEqual(saved["permission"], EXISTING_CONFIG["permission"])
        self.assertEqual(saved["plugin"], EXISTING_CONFIG["plugin"])
        self.assertIn("manageit", saved["providers"])

    def test_default_model_preserved_when_unchanged(self):
        self.write(EXISTING_CONFIG)
        config = cm.read_config(self.path)
        result = cm.merge_provider(config, "manageit", sample_entry(), default_model=None)
        self.assertEqual(result.config["model"], "existing/keep-me")

    def test_default_model_explicitly_changed(self):
        self.write(EXISTING_CONFIG)
        config = cm.read_config(self.path)
        result = cm.merge_provider(
            config, "manageit", sample_entry(),
            default_model="manageit/nemotron-3.5-lightning:free",
        )
        self.assertEqual(result.config["model"], "manageit/nemotron-3.5-lightning:free")

    def test_update_existing_provider_merges(self):
        self.write(EXISTING_CONFIG)
        config = cm.read_config(self.path)
        first = cm.merge_provider(config, "manageit", sample_entry(models=[("A", "manageit/a")]))
        second = cm.merge_provider(
            first.config, "manageit", sample_entry(models=[("B", "manageit/b")])
        )
        self.assertTrue(second.replaced_existing)
        self.assertEqual(list(second.config["providers"]["manageit"]["models"]), ["b"])
        self.assertIn("other", second.config["providers"])

    def test_deprecated_section_is_updated_in_place(self):
        legacy = {"provider": {"legacyprov": {"name": "Old", "npm": "x"}}}
        result = cm.merge_provider(legacy, "legacyprov", sample_entry("legacyprov"))
        self.assertTrue(result.deprecated_hit)
        self.assertIn("legacyprov", result.config["provider"])

    def test_thirty_models_roundtrip(self):
        models = [(f"Model {i}", f"manageit/model-{i}") for i in range(30)]
        result = cm.merge_provider({}, "manageit", sample_entry(models=models))
        cm.save_config(self.path, result.config)
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(len(saved["providers"]["manageit"]["models"]), 30)

    def test_malformed_json_raises_and_file_untouched(self):
        self.path.write_text('{"providers": {,}', encoding="utf-8")
        original = self.path.read_text(encoding="utf-8")
        with self.assertRaises(cm.ConfigError):
            cm.read_config(self.path)
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_jsonc_with_comments_parses(self):
        self.path.write_text(
            '{\n  // comment\n  "providers": {}, /* block */\n}\n', encoding="utf-8"
        )
        config = cm.read_config(self.path)
        self.assertEqual(config["providers"], {})

    def test_backup_created(self):
        self.write(EXISTING_CONFIG)
        config = cm.read_config(self.path)
        result = cm.merge_provider(config, "manageit", sample_entry())
        backup = cm.save_config(self.path, result.config)
        self.assertIsNotNone(backup)
        self.assertTrue(backup.exists())
        self.assertEqual(
            json.loads(backup.read_text(encoding="utf-8")), EXISTING_CONFIG
        )

    def test_no_backup_for_new_file(self):
        config = {"providers": {"x": sample_entry("x")}}
        backup = cm.save_config(self.path, config)
        self.assertIsNone(backup)
        self.assertTrue(self.path.exists())

    def test_atomic_write_leaves_no_temp_files(self):
        cm.save_config(self.path, {"providers": {}})
        leftovers = [p.name for p in self.dir.iterdir() if p.name.endswith(".tmp")]
        self.assertEqual(leftovers, [])

    def test_unicode_survives_roundtrip(self):
        entry = sample_entry(models=[("模型 一", "manageit/m1")])
        result = cm.merge_provider({}, "manageit", entry)
        cm.save_config(self.path, result.config)
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(saved["providers"]["manageit"]["models"]["m1"]["name"], "模型 一")


class TestOpenCodeCompatibility(unittest.TestCase):
    """Guards against regressions in the field names OpenCode 2.x expects."""

    def test_entry_uses_documented_field_names(self):
        entry = sample_entry()
        self.assertEqual(
            set(entry), {"name", "package", "settings", "headers", "models"}
        )
        for model in entry["models"].values():
            self.assertIn("modelID", model)
            self.assertNotIn("id", model)

    def test_chat_completions_package_is_default(self):
        self.assertEqual(sample_entry()["package"], pb.OPENAI_COMPATIBLE_PACKAGE)
        self.assertEqual(pb.OPENAI_COMPATIBLE_PACKAGE, "@ai-sdk/openai-compatible")

    def test_responses_api_package(self):
        entry = sample_entry(api_shape=pb.API_RESPONSES)
        # Only @ai-sdk/openai routes to /v1/responses in OpenCode 2.x.
        self.assertEqual(entry["package"], "@ai-sdk/openai")

    def test_api_shape_mapping_is_complete(self):
        self.assertEqual(
            set(pb.API_SHAPES), {pb.API_CHAT, pb.API_RESPONSES}
        )
        for package in pb.API_SHAPES.values():
            self.assertTrue(package.startswith("@ai-sdk/"))

    def test_no_environment_variable_placeholders(self):
        entry = sample_entry()
        blob = json.dumps(entry)
        self.assertNotIn("{env:", blob)
        self.assertNotIn("$", blob)


if __name__ == "__main__":
    unittest.main(verbosity=2)
