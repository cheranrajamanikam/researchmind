# Phase 5 Acceptance Criteria — Literature Graph

- **Given** a project with papers, **When** the literature graph is built, **Then** every citation edge connects two papers inside the corpus only (no dangling external nodes).
- **Given** concept/method/dataset edges are built from extracted fields, **Then** every edge stores `paper_id`, `page`, and a verbatim `quote` verified against stored page text.
- **Given** semantic clustering runs (`scikit-learn`), **Then** clusters receive user-editable labels persisted in SQLite (`PATCH /api/graph/clusters/{id}`).
- **Given** the user requests GraphML, CSV, or BibTeX export, **Then** valid parseable XML/CSV/BibTeX is returned containing the graph nodes, edges, and references.
- **Given** a corpus exceeds 500 nodes, **Then** the API/UI degrades cleanly with an explicit message recommending filtering by year or cluster.
- **Given** seminal and bridge lists are displayed, **Then** an explicit `"How this was computed"` explanation accompanies them with no novelty or quality verdicts.
