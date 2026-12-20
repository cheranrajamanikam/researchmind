# Phase 3 Acceptance Criteria — Topic Suggestion & Comparison Matrix

- **Given** an empty project library and `online_discovery=false`, **When** topic generation is requested, **Then** the API returns `status: "cold_start"` with zero fabricated topics and offers actions to upload papers or enable online discovery.
- **Given** papers exist in the library, **When** topics are generated, **Then** 5–10 candidates are returned (or fewer if evidence is thin) with framing, backend-resolved supporting quotes (`paper_id`, `page`, `quote` verbatim in stored text), what existing work covers, open gap, feasibility inputs, and risks. Candidates without supporting quotes are marked `"insufficient evidence"`.
- **Given** a candidate is rejected with a reason, **When** topics are regenerated, **Then** rejected topics are remembered and excluded from new candidates.
- **Given** a user sets custom criteria and weights for the comparison matrix, **Then** weighted ordering uses ONLY the user's weights (no AI score or "best topic" verdict language).
- **Given** a user pins, edits, merges, or rejects a candidate, **Then** changes persist in SQLite.
- **Given** the user selects a topic with written rationale, **Then** Checkpoint 2 (`topic_selected`) is recorded in the Decision Log.
