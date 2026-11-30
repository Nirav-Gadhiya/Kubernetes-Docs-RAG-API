
import hashlib
import json

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

PROCESSED_DIR = BASE_DIR / "data" / "processed"


# Initial chunking configuration
MAX_CHUNK_SIZE = 1200


def generate_chunk_id(url, heading, content, chunk_index):
    """
    Generate a deterministic, unique ID for each chunk.

    Including chunk_index distinguishes identical content
    appearing more than once on the same page.
    """

    unique_string = (
        f"{url}|{heading}|{chunk_index}|{content}"
    )

    return hashlib.sha256(
        unique_string.encode("utf-8")
    ).hexdigest()


def render_list(items, depth=0):
    """
    Convert structured list items into readable text.
    """

    result = []

    for item in items:

        indent = "  " * depth

        text = item.get("text", "")

        result.append(
            f"{indent}- {text}"
        )

        children = item.get("children", [])

        if children:
            result.append(
                render_list(children, depth + 1)
            )

    return "\n".join(result)


def render_table(rows):
    """
    Convert table rows into Markdown-style text.
    """

    if not rows:
        return ""

    lines = []

    for index, row in enumerate(rows):

        line = "| " + " | ".join(row) + " |"

        lines.append(line)

        # Treat the first row as the header.
        if index == 0:

            separator = "| " + " | ".join(
                ["---"] * len(row)
            ) + " |"

            lines.append(separator)

    return "\n".join(lines)


def render_block(block):
    """
    Convert structured HTML blocks into text
    suitable for embedding and retrieval.
    """

    block_type = block.get("type")

    if block_type == "heading":
        return ""

    if block_type == "paragraph":

        return block.get("content", "")

    if block_type == "note":

        label = block.get("label") or "Note"

        content = block.get("content", "")

        return f"[{label}]\n{content}"

    if block_type == "code":

        code = block.get("content", "")

        # Keep the original code unchanged inside
        # the Markdown code fence.
        return f"```text\n{code}```"

    if block_type == "list":

        items = block.get("items", [])

        return render_list(items)

    if block_type == "table":

        rows = block.get("rows", [])

        return render_table(rows)

    return ""


def split_long_text(text, max_size):
    """
    Split oversized non-code text without breaking words.

    This function is not used for code blocks.
    """

    words = text.split()

    pieces = []
    current = ""

    for word in words:

        candidate = (
            f"{current} {word}".strip()
        )

        if len(candidate) <= max_size:

            current = candidate

        else:

            if current:
                pieces.append(current)

            # A single unusually long word is retained
            # rather than silently discarded.
            current = word

    if current:
        pieces.append(current)

    return pieces


def create_chunks(document, max_size=MAX_CHUNK_SIZE):
    """
    Create heading-aware chunks from a structured document.

    Each chunk retains its source URL and section heading.
    Code examples are never split.
    """

    url = document.get("url", "")
    page_title = document.get("title", "Untitled Document")
    blocks = document.get("blocks", [])

    chunks = []

    current_heading = page_title
    current_parts = []
    current_size = 0

    def save_chunk():
        nonlocal current_parts, current_size

        if not current_parts:
            return

        content = "\n\n".join(current_parts).strip()

        if not content:
            current_parts = []
            current_size = 0
            return

        # Position-based index makes IDs unique even when
        # identical content appears more than once.
        chunk_index = len(chunks)

        chunk_id = generate_chunk_id(
            url,
            current_heading,
            content,
            chunk_index
        )

        embedding_text = (
            f"Document: {page_title}\n"
            f"Section: {current_heading}\n\n"
            f"{content}"
        )

        chunk = {
            "chunk_id": chunk_id,
            "page_title": page_title,
            "heading": current_heading,
            "source_url": url,
            "content": content,
            "content_hash": document.get("content_hash", ""),
            "chunk_index": chunk_index,
            "embedding_text": embedding_text
        }

        chunks.append(chunk)

        # Reset the current chunk.
        current_parts = []
        current_size = 0

    def add_part(text, block_type):
        nonlocal current_parts, current_size

        if not text:
            return

        # Code blocks must remain intact.
        if block_type == "code":

            if current_parts:
                save_chunk()

            current_parts.append(text)
            current_size = len(text)

            save_chunk()

            return

        # Split oversized non-code content.
        if len(text) > max_size:

            if current_parts:
                save_chunk()

            pieces = split_long_text(text, max_size)

            for piece in pieces:
                current_parts.append(piece)
                current_size = len(piece)

                save_chunk()

            return

        # Start a new chunk if adding this block
        # would exceed the maximum chunk size.
        if (
            current_parts
            and current_size + len(text) + 2 > max_size
        ):
            save_chunk()

        current_parts.append(text)
        current_size += len(text) + 2

    for block in blocks:

        block_type = block.get("type")

        # A heading starts a new section.
        if block_type == "heading":

            save_chunk()

            current_heading = block.get(
                "heading",
                page_title
            )

            continue

        text = render_block(block)

        if text:
            add_part(text, block_type)

    # Save the final remaining chunk.
    save_chunk()

    return chunks

def load_processed_documents():

    documents = []

    for file_path in PROCESSED_DIR.glob("*.json"):

        with open(
            file_path,
            "r",
            encoding="utf-8"
        ) as file:

            document = json.load(file)

            documents.append(document)

    return documents


def run_chunking():

    documents = load_processed_documents()

    all_chunks = []

    for document in documents:

        chunks = create_chunks(document)

        all_chunks.extend(chunks)

        print(
            f"{document['title']}: "
            f"{len(chunks)} chunks created"
        )

    print("\n========== CHUNKING SUMMARY ==========")

    print(f"Documents processed: {len(documents)}")

    print(f"Total chunks created: {len(all_chunks)}")

    return all_chunks


if __name__ == "__main__":

    chunks = run_chunking()

    output_path = (
        BASE_DIR / "data" / "chunks.json"
    )

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            chunks,
            file,
            indent=2,
            ensure_ascii=False
        )

    print(f"\nChunks saved to: {output_path}")
