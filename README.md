# AppMixo Documentation RAG Assistant

A documentation-based Retrieval-Augmented Generation (RAG) application built with **Python, FastAPI, ChromaDB, Sentence Transformers, and Google Gemini**.

The application scrapes Kubernetes documentation pages, cleans and structures their content, generates semantic embeddings, stores document chunks in ChromaDB, and answers user questions using only the retrieved documentation.

If the documentation does not contain relevant information, the application refuses to answer.

---

## 1. Features

- **Web scraping:** Scrapes documentation pages from a predefined `urls.txt` file.
- **Duplicate URL handling:** Normalizes URLs and removes duplicate entries.
- **Broken URL handling:** Handles unavailable pages without stopping the entire scraping process.
- **Robots.txt compliance:** Checks website crawling permissions before fetching pages.
- **Rate limiting:** Introduces delays between requests to avoid overloading the documentation website.
- **Caching:** Stores previously fetched pages and uses HTTP caching headers where available to avoid unnecessary downloads.
- **Content cleaning:** Extracts headings, paragraphs, lists, tables, notes, and code examples while removing navigation and other unnecessary page elements.
- **Intelligent chunking:** Creates heading-aware document chunks and keeps code examples intact.
- **Semantic embeddings:** Uses Sentence Transformers to convert documents and questions into vector representations.
- **Vector database:** Uses ChromaDB for persistent semantic search.
- **RAG-based answers:** Uses Google Gemini to generate answers based on retrieved documentation.
- **Source references:** Returns source page URLs and section headings with generated answers.
- **Out-of-scope detection:** Refuses questions that do not have relevant documentation.
- **REST API:** Provides FastAPI endpoints for retrieval and question answering.
- **Evaluation:** Includes an evaluation script to measure retrieval accuracy and refusal accuracy.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python 3.11 |
| Backend framework | FastAPI |
| Web scraping | Requests, BeautifulSoup |
| HTML parsing | BeautifulSoup, lxml |
| Text embeddings | Sentence Transformers |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2` |
| Vector database | ChromaDB |
| LLM | Google Gemini |
| API validation | Pydantic |
| Evaluation | Python, Requests, Pytest |

### Why these technologies?

**Sentence Transformers – all-MiniLM-L6-v2**

- Lightweight sentence embedding model.
- Produces 384-dimensional embeddings.
- Can run locally without requiring an external embedding API.
- Uses the same embedding model for document indexing and query encoding.

**ChromaDB**

- Provides persistent local vector storage.
- Supports similarity-based semantic retrieval.
- Supports metadata filtering and document upserts.
- Easy to run locally without managing a separate database server.

**Google Gemini**

- Generates natural-language answers using retrieved documentation.
- Supports context-based question answering.
- Can be instructed to avoid answering questions unsupported by the retrieved content.

## 3. Project Architecture

```text
                  Documentation URLs
                         |
                         v
                  Web Scraper
                         |
                         v
                  Robots.txt Check
                         |
                         v
                  URL Normalization
                         |
                         v
                  HTML Content Cleaning
                         |
                         v
                  Structured Documents
                         |
                         v
                    Chunking
                         |
                         v
                 Sentence Transformers
                         |
                         v
                    ChromaDB
                         |
                         |
              User submits a question
                         |
                         v
                  FastAPI Endpoint
                         |
                         v
                 Query Embeddings
                         |
                         v
                 Semantic Retrieval
                         |
                         v
                Relevance Threshold
                         |
                 +-------+-------+
                 |               |
             Relevant        Not Relevant
                 |               |
                 v               v
            Gemini LLM       Refuse Answer
                 |
                 v
             Final Answer
                 |
                 v
          Source References
```

## 4. Project Structure

```text
appmixo_assessment/
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   │
│   ├── scraper/
│   │   ├── __init__.py
│   │   ├── crawler.py
│   │   ├── cleaner.py
│   │   └── robots.py
│   │
│   ├── ingestion/
│   │   ├── __init__.py
│   │   ├── chunker.py
│   │   ├── embeddings.py
│   │   └── indexer.py
│   │
│   ├── retrieval/
│   │   └── search.py
│   │
│   ├── generation/
│   │   └── llm.py
│   │
│   └── api/
│       └── routes.py
│
├── data/
│   ├── urls.txt
│   ├── raw/
│   ├── processed/
│   ├── cache/
│   └── chunks.json
│
├── storage/
│   └── chroma_db/
│
├── evaluation/
│   ├── questions.json
│   ├── evaluate.py
│   └── evaluation_report.json
│
├── scripts/
│   └── index_documents.py
│
├── tests/
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## 5. Installation and Setup

### Prerequisites

- Python 3.11
- Git
- Google Gemini API key
- Internet connection for scraping documentation and downloading the embedding model

### Step 1: Clone the repository

```bash
git clone https://github.com/Nirav-Gadhiya/Kubernetes-Docs-RAG-API.git

cd appmixo_assessment
```

### Step 2: Create a virtual environment

**Windows:**

```powershell
python -m venv venv

venv\Scripts\activate
```

**Linux/macOS:**

```bash
python3 -m venv venv

source venv/bin/activate
```

### Step 3: Install dependencies

```bash
pip install --upgrade pip

pip install -r requirements.txt
```

### Step 4: Configure environment variables

Create a `.env` file in the project root using `.env.example` as a reference.

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.8-flash
```

Replace the API key with your own Google Gemini API key.

**Never commit your `.env` file or expose your API key publicly.**

## 6. Scraping and Data Collection

The documentation URLs are maintained in:

```text
data/urls.txt
```

Run the crawler:

```bash
python -m app.scraper.crawler
```

The crawler:

1. Reads the URLs from `urls.txt`.
2. Normalizes URLs and removes duplicates.
3. Checks robots.txt permissions.
4. Applies request rate limiting.
5. Fetches documentation pages.
6. Uses cached content and HTTP validators where available.
7. Handles broken or unavailable URLs.
8. Extracts and cleans useful documentation content.
9. Saves structured documents in `data/processed/`.

To explicitly refresh cached pages:

```bash
python -m app.scraper.crawler --refresh
```

## 7. Document Processing and Chunking

After scraping, convert the structured documents into retrieval-friendly chunks.

```bash
python -m app.ingestion.chunker
```

The chunking process:

- Preserves document headings.
- Groups related paragraphs and lists.
- Retains tables and notes.
- Keeps code examples together without splitting them.
- Stores source URL and heading metadata with every chunk.
- Generates deterministic chunk identifiers.

Each chunk contains metadata such as:

```json
{
    "chunk_id": "unique_chunk_identifier",
    "page_title": "Kubernetes Pods",
    "heading": "What is a Pod?",
    "source_url": "https://v1-33.docs.kubernetes.io/docs/concepts/workloads/pods/",
    "content": "Documentation content...",
    "content_hash": "document_hash",
    "chunk_index": 0
}
```

Generated chunks are stored in:

```text
data/chunks.json
```

## 8. Embeddings and ChromaDB Indexing

The project uses:

`sentence-transformers/all-MiniLM-L6-v2`

The model converts document chunks and user queries into 384-dimensional vector embeddings.

Run the indexing script:

```bash
python scripts/index_documents.py
```

The indexing process:

1. Loads the generated document chunks.
2. Generates embeddings in batches.
3. Stores embeddings and associated metadata in ChromaDB.
4. Uses persistent local storage.
5. Supports repeat indexing without creating duplicate records.
6. Replaces existing page chunks when page content changes.

ChromaDB is stored locally in:

```text
storage/chroma_db/
```

**Database setup:** The ChromaDB database is generated automatically by running the indexing process. There is no requirement to download or manually create a database beforehand.

## 9. Running the Application

Start the FastAPI server:

```bash
uvicorn app.main:app --reload
```

Application URL:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

## 10. API Endpoints

### GET /

Returns application information or status.

### GET /health

Checks application health.

### POST /retrieve

Retrieves relevant documentation chunks without generating an LLM response.

**Request:**

```json
{
    "question": "What is a Kubernetes Pod?"
}
```

**Purpose:**

- Generates query embeddings.
- Searches ChromaDB.
- Returns relevant document chunks.
- Includes source URL and heading metadata.
- Helps evaluate retrieval independently of LLM generation.

### POST /ask

Accepts a question and generates an answer using retrieved documentation.

**Request:**

```json
{
    "question": "What is a Kubernetes Pod?"
}
```

**Example response:**

```json
{
    "answer": "A Kubernetes Pod is the smallest deployable unit in Kubernetes. It represents one or more containers that share storage and network resources.",
    "refused": false,
    "sources": [
        {
            "page_title": "Kubernetes Pods",
            "heading": "What is a Pod?",
            "source_url": "https://v1-33.docs.kubernetes.io/docs/concepts/workloads/pods/"
        }
    ]
}
```

*The response above is an illustrative example; actual answer wording depends on the retrieved context and LLM response.*

### Out-of-scope question

**Request:**

```json
{
    "question": "Who won the FIFA World Cup in 2022?"
}
```

The application should return a refusal signal:

```json
{
    "answer": "The documentation does not contain relevant information to answer this question.",
    "refused": true,
    "sources": []
}
```

*Illustrative response format.*

## 11. Evaluation

The project includes a labeled question dataset:

```text
evaluation/questions.json
```

Run the evaluation script:

```bash
python -m evaluation.evaluate
```

The evaluator checks:

- Whether expected documentation sources are retrieved for in-scope questions.
- Whether out-of-scope questions are correctly refused.
- The number of successful retrievals.
- Retrieval accuracy.
- Refusal accuracy.
- Failed questions and their error details.

In-scope questions are tested through `/retrieve`, while out-of-scope questions are tested through `/ask`.

This separates retrieval evaluation from LLM generation and avoids consuming unnecessary LLM requests during retrieval testing.

### Evaluation Results

The current evaluation dataset contains nine questions.

| Metric | Result |
|---|---:|
| Total questions | 9 |
| In-scope questions | 6 |
| Successful retrievals | 6 |
| Retrieval accuracy | 100% |
| Out-of-scope questions | 3 |
| Correct refusals | 3 |
| Refusal accuracy | 100% |
| Total failures | 0 |

**Evaluation note:** These results are from a self-created test dataset of nine questions. They are not a guarantee of performance on unseen questions or the assessment's additional test cases.

The evaluation report is saved to:

```text
evaluation/evaluation_report.json
```

## 12. Running Tests

Run the unit tests using:

```bash
python -m pytest tests/ -v
```

The tests cover individual components such as:

- HTML cleaning.
- Document chunking.
- Embedding generation.
- Retrieval-related functionality.

## 13. Design Decisions

### Why local embeddings?

Using Sentence Transformers avoids requiring an external embedding API and makes document indexing and query embedding consistent.

### Why ChromaDB?

ChromaDB provides persistent vector storage and supports semantic similarity search without requiring a separately managed database server.

### Why Gemini?

Gemini provides natural-language generation capabilities and can use retrieved documentation as context to generate grounded answers.

### Why separate retrieval and answer endpoints?

Separating `/retrieve` and `/ask` allows retrieval quality to be measured independently of LLM generation. It also reduces unnecessary LLM API usage during evaluation.

## 14. Known Limitations

- Retrieval quality depends on chunk size, embedding quality, and similarity threshold.
- The embedding model has a maximum sequence length, so long inputs may be truncated.
- Very large code examples may exceed the embedding model's input limit even though they remain intact in stored chunks.
- The initial evaluation dataset is relatively small.
- LLM availability and API quotas can affect answer generation.
- The application currently focuses on the provided Kubernetes documentation pages rather than crawling arbitrary websites.
- The current refusal mechanism relies on retrieval relevance and the configured similarity threshold.

## 15. Future Improvements

- Introduce hybrid search combining keyword and semantic retrieval.
- Add a reranking model to improve retrieval relevance.
- Implement more comprehensive retrieval evaluation with additional labeled questions.
- Add token-aware chunking to better respect embedding model limits.
- Improve refusal detection using confidence calibration and stronger relevance evaluation.
- Add support for incremental page-level re-indexing and more comprehensive indexing consistency checks.
- Introduce automated integration tests for the complete RAG pipeline.

## 16. AI Tools Used

AI assistance was used during development for:

- Understanding and planning the RAG architecture.
- Debugging scraping, chunking, embedding, and indexing issues.
- Reviewing API implementation and error handling.
- Designing evaluation cases and interpreting evaluation results.
- Improving documentation and code organization.

The application implementation, testing, and evaluation were carried out as part of this assessment.

## 17. Conclusion

This project demonstrates an end-to-end documentation-based RAG system using Python and FastAPI.

It covers documentation scraping, content cleaning, chunking, semantic embeddings, vector indexing, retrieval, grounded answer generation, source references, refusal handling, and evaluation.

The implementation is designed to be reproducible on a clean machine using the setup and indexing instructions provided above.
