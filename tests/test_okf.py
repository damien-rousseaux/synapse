from knowledge.okf import parse_concept, render_concept


def test_okf_accepts_only_required_type_and_preserves_extensions():
    source = """---
type: Unknown Future Type
x-extra: {keep: true}
---

# Body
Knowledge is portable.
"""
    concept = parse_concept("ideas/portable.md", source)

    assert concept is not None
    assert concept.id == "ideas/portable"
    assert concept.type == "Unknown Future Type"
    assert concept.metadata["x-extra"] == {"keep": True}
    round_trip = parse_concept(concept.path, render_concept(concept.metadata, concept.body))
    assert round_trip and round_trip.metadata["x-extra"] == {"keep": True}


def test_okf_skips_nonconcept_and_reserved_documents():
    assert parse_concept("README.md", "# No frontmatter") is None
    assert parse_concept("index.md", "---\ntype: Concept\n---\n") is None
    assert parse_concept("notes.md", "---\ntitle: Missing type\n---\n") is None


def test_okf_reports_invalid_frontmatter():
    try:
        parse_concept("bad.md", "---\ntype: [invalid\n---\n")
    except Exception as error:
        assert "bad.md" in str(error)
    else:
        raise AssertionError("Malformed frontmatter should be rejected")
