// Governance layer (ADR-0015, designs borrowed from deeplethe/utopia — issue #1):
// human-review queue for entity merges, and conflict tracking on re-ingestion.
CREATE CONSTRAINT merge_proposal_id IF NOT EXISTS
FOR (p:MergeProposal) REQUIRE p.id IS UNIQUE;
CREATE CONSTRAINT conflict_id IF NOT EXISTS
FOR (c:Conflict) REQUIRE c.id IS UNIQUE;
