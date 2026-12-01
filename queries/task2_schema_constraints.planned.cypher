// Step 4 DESIGN ONLY. Apply to the intended Task 2 database when ingestion is implemented.
// Existing Movie/Person constraints are retained. No facts are inserted here.
CREATE CONSTRAINT work_work_id IF NOT EXISTS
FOR (w:Work) REQUIRE w.work_id IS UNIQUE;
// Required properties, allowed kinds, evidence, direction and per-pair uniqueness
// additionally require importer/checker validation. This DDL is not sufficient alone.
