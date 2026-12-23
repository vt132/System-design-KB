---
id: serviette
kind: component
level: stub
reviewed: false
category: compute
abstract: Serviette is an always-up-to-date RAG server built on the Pathway Live Data Framework for synchronizing
  documents with vector databases.
tags:
- event-driven
facets:
  license:
  - MIT
  license_class:
  - open_source
  maintenance: active
links:
  homepage: https://github.com/pathwaycom/serviette/blob/main/docs/README.md
  repo: https://github.com/pathwaycom/serviette
---

## What it is

Serviette is a no-code RAG (Retrieval-Augmented Generation) server that indexes documents from a folder into a vector database and provides a REST API and chat interface. Built on top of the Pathway Live Data Framework, it automatically watches for document changes—such as edits, additions, or deletions—and updates the index in real time. It is typically used by organizations to quickly spin up self-hosted, constantly synchronized question-answering systems over internal document repositories.
