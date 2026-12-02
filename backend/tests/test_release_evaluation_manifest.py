"""Validate the release-evaluation manifest against collected regression tests."""
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "backend" / "evaluation" / "release_readiness_cases.json"
REQUIRED_AREAS = {
    "retrieval_and_authority", "source_authority", "citation_integrity",
    "material_claim_verification", "prompt_injection", "freshness",
    "conflict_detection", "jurisdiction", "ambiguity", "compound_questions",
    "resource_limits", "safe_fallback", "provider_reliability_and_privacy",
    "fetch_security", "api_resource_limits", "privacy",
}


def load_manifest():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert data["schema_version"] == "1.0"
    assert data["evaluation_mode"] == "deterministic_regression"
    assert data["external_network_required"] is False
    assert data["human_reviewed"] is False
    cases = data["cases"]
    assert len(cases) >= 25
    assert len({case["id"] for case in cases}) == len(cases)
    assert REQUIRED_AREAS.issubset({case["area"] for case in cases})
    return data


def test_release_evaluation_manifest_maps_every_case_to_real_tests():
    data = load_manifest()
    missing = []
    mapped_nodes = set()
    for case in data["cases"]:
        assert case["expected"].strip()
        assert case["tests"]
        for node_id in case["tests"]:
            path_text, separator, function_name = node_id.partition("::")
            assert separator and function_name.startswith("test_")
            path = ROOT / path_text
            if not path.is_file():
                missing.append(node_id)
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            functions = {
                node.name for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
            if function_name not in functions:
                missing.append(node_id)
            mapped_nodes.add(node_id)
    assert not missing, f"Evaluation cases reference missing tests: {missing}"
    assert len(mapped_nodes) >= 25


def test_release_evaluation_cases_have_unique_ids_and_supported_scope():
    data = load_manifest()
    assert data["jurisdiction"] == "Papua New Guinea"
    assert all(case["id"].startswith(("png-", "routine-", "high-", "class-", "inactive-", "citation-", "unsupported-", "eligibility-", "must-", "retrieved-", "stale-", "cross-", "unknown-", "known-", "national-", "non-", "ambiguous-", "compound-", "single-", "one-", "failed-", "model-", "ssrf-", "request-", "metrics-")) for case in data["cases"])
