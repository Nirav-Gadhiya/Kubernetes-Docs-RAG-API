
from app.ingestion.chunker import create_chunks


def test_heading_aware_chunking():

    document = {
        "url": "https://example.com/pods/",
        "title": "Pods",
        "blocks": [
            {
                "type": "heading",
                "level": 2,
                "heading": "What is a Pod?"
            },
            {
                "type": "paragraph",
                "heading": "What is a Pod?",
                "content": "A Pod is the smallest deployable unit."
            },
            {
                "type": "heading",
                "level": 2,
                "heading": "Pod Lifecycle"
            },
            {
                "type": "paragraph",
                "heading": "Pod Lifecycle",
                "content": "A Pod has different lifecycle phases."
            }
        ]
    }

    chunks = create_chunks(document)

    assert len(chunks) == 2

    assert chunks[0]["heading"] == "What is a Pod?"

    assert chunks[1]["heading"] == "Pod Lifecycle"


def test_code_block_is_not_split():

    code = (
        "apiVersion: v1\n"
        "kind: Pod\n"
        "metadata:\n"
        "  name: nginx\n"
    )

    document = {
        "url": "https://example.com/pods/",
        "title": "Pods",
        "blocks": [
            {
                "type": "heading",
                "level": 2,
                "heading": "Creating a Pod"
            },
            {
                "type": "code",
                "heading": "Creating a Pod",
                "content": code
            }
        ]
    }

    chunks = create_chunks(
        document,
        max_size=20
    )

    assert len(chunks) == 1

    assert code in chunks[0]["content"]


def test_note_is_preserved():

    document = {
        "url": "https://example.com/deployments/",
        "title": "Deployments",
        "blocks": [
            {
                "type": "heading",
                "level": 2,
                "heading": "ReplicaSets"
            },
            {
                "type": "note",
                "heading": "ReplicaSets",
                "label": "Note:",
                "content": "Do not manage ReplicaSets owned by a Deployment."
            }
        ]
    }

    chunks = create_chunks(document)

    assert len(chunks) == 1

    assert "[Note:]" in chunks[0]["content"]

    assert "Do not manage ReplicaSets" in chunks[0]["content"]


def test_chunk_ids_are_deterministic():

    document = {
        "url": "https://example.com/pods/",
        "title": "Pods",
        "blocks": [
            {
                "type": "paragraph",
                "heading": "Pods",
                "content": "A Pod runs containers."
            }
        ]
    }

    first = create_chunks(document)

    second = create_chunks(document)

    assert first[0]["chunk_id"] == second[0]["chunk_id"]
