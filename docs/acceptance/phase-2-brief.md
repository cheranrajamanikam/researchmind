# Phase 2 Acceptance Criteria — Research Brief Wizard & Taxonomy

- **Given** the shipped taxonomy JSON in `backend/app/data/taxonomy/v1.json`, **When** validated against `schema.json` using `jsonschema`, **Then** it passes with >=10 broad domains (12 shipped) and every domain has subfields, problem types, and data/modalities.
- **Given** a user adds a custom taxonomy node, **When** fetched again, **Then** it is returned from `user_taxonomy_nodes` merged with the shipped taxonomy, and the shipped JSON file on disk is untouched.
- **Given** a user opens `/brief`, **When** they click 2+ domain chips, **Then** the interdisciplinary flag turns on automatically and a sublevel panel appears for each selected domain.
- **Given** a level in the wizard, **When** a user chooses "Other" free text or explicitly clicks Skip, **Then** the selection or skip record is persisted and displayed on the brief summary.
- **Given** a user navigates back/forward or reloads the page mid-wizard, **When** autosave has fired, **Then** draft data is preserved with zero loss.
- **Given** two browser tabs edit the same `ResearchBrief` version, **When** the second tab submits a stale `base_version`, **Then** the API returns `409 BRIEF_VERSION_CONFLICT` with no silent overwrite.
- **Given** the user clicks "Suggest options" for a level, **When** a model is reachable, **Then** suggestions appear labeled `AI suggestion` and nothing is applied until clicked. **When** no model is reachable, **Then** the button is disabled with the reason shown.
- **Given** the user completes or skips all required levels and clicks Confirm Brief with a rationale, **Then** Checkpoint 1 (`brief_confirmed`) is recorded in the Decision Log with the confirmed `ResearchBrief` version.
