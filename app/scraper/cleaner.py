from bs4 import BeautifulSoup, NavigableString, Tag


# Elements that should not be part of documentation.
REMOVE_SELECTORS = [
    "nav",
    "header",
    "footer",
    "aside",
    "script",
    "style",
    "noscript",
    "form",
    "button",
    ".td-sidebar",
    ".td-toc",
    ".breadcrumbs",
    ".feedback",
    ".edit-this-page",
    ".pageinfo",
    ".pagination",
    ".site-footer",
    ".site-header",
]

HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}

NOTE_CLASSES = {
    "note",
    "warning",
    "tip",
    "important",
    "caution",
    "admonition",
    "alert",
    "alert-info",
    "alert-warning",
    "alert-danger",
    "alert-success",
}


def get_page_content(soup):
    """
    Locate the main documentation content.
    """

    selectors = [
        "main .td-content",
        "main article",
        "main",
        "article",
        '[role="main"]',
        "#content",
        "body",
    ]

    for selector in selectors:

        element = soup.select_one(selector)

        if element:
            return element

    return None


def extract_list_items(list_element):
    """
    Extract ordered or unordered list items,
    including nested list items.
    """

    items = []

    for li in list_element.find_all("li", recursive=False):

        # Extract direct text without nested list content.
        direct_parts = []

        for child in li.children:

            if isinstance(child, NavigableString):
                direct_parts.append(str(child))

            elif isinstance(child, Tag) and child.name not in {
                "ul", "ol"
            }:
                direct_parts.append(
                    child.get_text(" ", strip=True)
                )

        item_text = " ".join(
            part.strip()
            for part in direct_parts
            if part.strip()
        )

        nested_items = []

        for nested_list in li.find_all(
            ["ul", "ol"],
            recursive=False
        ):
            nested_items.extend(
                extract_list_items(nested_list)
            )

        items.append({
            "text": item_text,
            "children": nested_items
        })

    return items


def extract_table(table):
    """
    Extract table headers and rows.
    """

    rows = []

    for tr in table.find_all("tr"):

        cells = []

        for cell in tr.find_all(
            ["th", "td"],
            recursive=False
        ):

            cells.append(
                cell.get_text(" ", strip=True)
            )

        if cells:
            rows.append(cells)

    return rows



def is_note(element):
    """
    Identify documentation notes, alerts and warning boxes.
    """

    classes = {
        str(class_name).lower()
        for class_name in element.get("class", [])
    }

    role = element.get("role", "").lower()

    # Bootstrap alerts, Kubernetes admonitions,
    # and other alert-style containers.
    if classes.intersection(NOTE_CLASSES):
        return True

    if role == "alert":
        return True

    return False


def extract_note(element):
    """
    Extract note text, its label and any code examples
    without losing the original documentation heading.
    """

    # Make a separate copy so the original HTML remains unchanged.
    note_soup = BeautifulSoup(str(element), "lxml")

    note_element = note_soup.find(element.name)

    if note_element is None:
        return None

    # Extract note heading such as Note:, Warning:, Tip:
    label_element = note_element.find(
        ["h1", "h2", "h3", "h4", "h5", "h6"]
    )

    label = None

    if label_element:
        label = label_element.get_text(
            " ",
            strip=True
        )

        label_element.decompose()

    # Extract code blocks separately.
    code_blocks = []

    for pre in note_element.find_all("pre"):

        # Preserve code content without stripping whitespace.
        code_blocks.append(pre.get_text())

        pre.decompose()

    # Extract remaining note text.
    content = note_element.get_text(
        " ",
        strip=True
    )

    return {
        "label": label,
        "content": content,
        "code_blocks": code_blocks
    }


def clean_html(html, url):
    """
    Extract structured documentation from HTML.

    Preserves headings, paragraphs, lists, tables,
    notes and code blocks.
    """

    soup = BeautifulSoup(html, "lxml")

    # Remove unwanted HTML elements.
    for selector in REMOVE_SELECTORS:

        for element in soup.select(selector):
            element.decompose()

    content_element = get_page_content(soup)

    if content_element is None:
        raise ValueError("Could not locate page content")

    # Extract page title.
    title_element = (
        content_element.find("h1")
        or soup.find("h1")
        or soup.find("title")
    )

    title = (
        title_element.get_text(" ", strip=True)
        if title_element
        else url
    )

    blocks = []

    current_heading = title

    def add_block(block_type, **kwargs):

        block = {
            "type": block_type,
            "heading": current_heading
        }

        block.update(kwargs)

        blocks.append(block)

    def process_element(parent):

        nonlocal current_heading

        for element in parent.children:

            # if not isinstance(element, Tag):
            #     continue

            # Handle direct text inside div and other containers.
            if isinstance(element, NavigableString):

                text_content = str(element).strip()

                if text_content:
                    add_block(
                        "paragraph",
                        content=text_content
                    )

                continue

            if not isinstance(element, Tag):
                continue

            tag = element.name


            # Handle notes and alert containers BEFORE processing
            # their internal headings and text.
            if tag == "blockquote" or is_note(element):

                note_data = extract_note(element)

                if note_data and (
                    note_data["content"] or note_data["code_blocks"]
                ):

                    add_block(
                        "note",
                        label=note_data["label"],
                        content=note_data["content"]
                    )

                    for code_content in note_data["code_blocks"]:

                        add_block(
                            "code",
                            content=code_content
                        )

                continue


            # 1. Headings
            if tag in HEADING_TAGS:

                heading_text = element.get_text(
                    " ",
                    strip=True
                )

                if heading_text:

                    current_heading = heading_text

                    add_block(
                        "heading",
                        level=int(tag[1]),
                        heading=heading_text
                    )

                continue

            # 2. Code blocks
            if tag == "pre":

                # Important:
                # Do not strip whitespace or add separators.
                # get_text() preserves the text inside pre.
                code_content = element.get_text()

                if code_content:

                    add_block(
                        "code",
                        content=code_content
                    )

                continue

            # 3. Tables
            if tag == "table":

                rows = extract_table(element)

                if rows:

                    add_block(
                        "table",
                        rows=rows
                    )

                continue

            # 4. Ordered and unordered lists
            if tag in {"ul", "ol"}:

                items = extract_list_items(element)

                if items:

                    add_block(
                        "list",
                        list_type=tag,
                        items=items
                    )

                continue

            # # 5. Notes, warnings and blockquotes
            # if tag == "blockquote" or is_note(element):

            #     # A note may contain code examples.
            #     # Preserve those separately.
            #     for pre in element.find_all("pre"):

            #         code_content = pre.get_text()

            #         if code_content:

            #             add_block(
            #                 "code",
            #                 content=code_content
            #             )

            #     # Remove pre blocks from the note's text.
            #     note_copy = BeautifulSoup(
            #         str(element),
            #         "lxml"
            #     )

            #     for pre in note_copy.find_all("pre"):
            #         pre.decompose()

            #     note_text = note_copy.get_text(
            #         "\n",
            #         strip=True
            #     )

            #     if note_text:

            #         add_block(
            #             "note",
            #             content=note_text
            #         )

            #     continue

            # 6. Paragraphs
            if tag == "p":

                paragraph = element.get_text(
                    " ",
                    strip=True
                )

                if paragraph:

                    add_block(
                        "paragraph",
                        content=paragraph
                    )

                continue

            # 7. Generic containers.
            # Continue recursively to find useful content.
            process_element(element)

    process_element(content_element)

    return {
        "url": url,
        "title": title,
        "blocks": blocks
    }
