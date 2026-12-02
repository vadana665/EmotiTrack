# EmotiTrack knowledge base

Short, plain-language articles written for EmotiTrack's RAG chatbot. They contain
general wellbeing information only — no diagnostic criteria, no medication or
treatment advice. The `source` and `url` in each file's front matter point to a
reputable organisation for authoritative further reading; the text itself is an
original summary, so check the linked source before relying on it.

Add a new article by creating a `.md` file with the same front-matter fields
(`title`, `topic`, `source`, `url`). Restart the API (in-memory store) or run
`python -m rag.ingest` (Pinecone) to index it.
