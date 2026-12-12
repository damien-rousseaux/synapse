"""Small offline reference set for retrieval and evidence checks."""

import json
from pathlib import Path

from knowledge.service import KnowledgeService
from knowledge.store import Store


CORPUS = Path(__file__).parent / "quality"


def test_reference_retrieval_and_abstention(tmp_path):
    service = KnowledgeService(Store(tmp_path / "data"))
    source = service.add_source(str(CORPUS / "documents"))
    service.ingest(source["id"])
    cases = json.loads((CORPUS / "cases.json").read_text(encoding="utf-8"))["search"]
    relevant_found = relevant_total = returned_total = 0
    no_answer_count = correct_abstentions = 0
    for case in cases:
        paths = {result["path"] for result in service.search(case["query"], limit=3)}
        expected = set(case["relevant"])
        if expected:
            matched = paths & expected
            relevant_found += len(matched)
            relevant_total += len(expected)
            returned_total += len(paths)
            assert matched == expected, f"Recall for {case['query']}: {matched}/{expected}"
        else:
            no_answer_count += 1
            response = service.chat(case["query"])
            abstained = not paths and not response["evidence"] and response["mode"] == "retrieval_only"
            correct_abstentions += int(abstained)
            assert abstained, case["query"]
    recall = relevant_found / relevant_total
    precision = relevant_found / returned_total if returned_total else 0
    abstention = correct_abstentions / no_answer_count
    assert recall == 1, f"Recall@3: {recall:.2f}"
    assert precision >= 0.8, f"Precision@3: {precision:.2f}"
    assert abstention == 1, f"Abstention: {abstention:.2f}"


def test_reference_extraction_evidence(tmp_path):
    cases = json.loads((CORPUS / "cases.json").read_text(encoding="utf-8"))["evidence"]
    documents = [
        {"source_path": path.name, "text": path.read_text(encoding="utf-8")}
        for path in (CORPUS / "documents").glob("*.md")
    ]
    service = KnowledgeService(Store(tmp_path / "data"))
    true_positive = false_positive = false_negative = 0
    for case in cases:
        evidence = [{"source_path": case["source_path"], "quote": case["quote"]}]
        output = {"changes": [{
            "operation": "create", "title": "Reference concept", "type": "Concept",
            "claims": [{"text": "A reference claim.", "evidence": evidence}],
        }]}
        accepted = bool(service._parse_wiki_changes(json.dumps(output), documents, {}))
        true_positive += int(accepted and case["valid"])
        false_positive += int(accepted and not case["valid"])
        false_negative += int(not accepted and case["valid"])
        assert accepted == case["valid"], case
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0
    assert precision == 1, f"Evidence precision: {precision:.2f}"
    assert recall == 1, f"Evidence recall: {recall:.2f}"
