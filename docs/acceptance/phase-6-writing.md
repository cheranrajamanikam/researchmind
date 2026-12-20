# Phase 6 Acceptance Criteria — Writing Support, Authorship Ledger & Exports

- **Given** a project has suggested (unaccepted) survey paragraphs, **When** syncing accepted paragraphs into the manuscript, **Then** zero unaccepted paragraphs enter the manuscript.
- **Given** a human creates a paragraph OR accepts/edits a survey paragraph, **Then** an `authorship_ledger` row records origin (`human` | `ai_drafted_accepted` | `ai_drafted_edited`), provider/model, and chunk_ids.
- **Given** the user exports the AI-use disclosure statement (Markdown or LaTeX), **Then** counts match the ledger and include a note that venue policies vary.
- **Given** the user exports the manuscript in Markdown, LaTeX, BibTeX, or DOCX, **Then** valid files are returned containing only accepted/human manuscript text.
- **Given** the user runs the pre-submission bundle or uploads a `.md`/`.tex`/`.docx` draft, **Then** citations are matched to library papers and numeric/overclaim/citation checks are reported as analytical estimates, never verdicts.
