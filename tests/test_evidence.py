from knowledge.evidence import evidence_snapshot, references_valid


def test_snapshot_tracks_bundle_and_exact_returned_evidence():
    evidence = [{"path": "guide.md", "excerpt": "First version"}]
    first = evidence_snapshot("commit-a", evidence)
    assert first == evidence_snapshot("commit-a", [{"excerpt": "First version", "path": "guide.md"}])
    assert first != evidence_snapshot("commit-b", evidence)
    assert first != evidence_snapshot("commit-a", [{"path": "guide.md", "excerpt": "Updated"}])


def test_numeric_references_require_existing_evidence():
    assert references_valid("Source [1] and [2].", 2)
    assert not references_valid("No citations.", 2)
    assert not references_valid("Invalid [0] and [1].", 2)
    assert not references_valid("Invalid [3].", 2)
