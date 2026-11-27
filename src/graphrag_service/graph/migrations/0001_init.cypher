// Initial graph schema: uniqueness constraints and a full-text index for
// entity lookup. Vector indexes are added in a later migration once the
// embedding model (and therefore dimension) is final.
// NOTE: Cypher has no `--` line comments — only `//` and `/* */`.
CREATE CONSTRAINT document_id IF NOT EXISTS
FOR (d:Document) REQUIRE d.id IS UNIQUE;
CREATE CONSTRAINT chunk_id IF NOT EXISTS
FOR (c:Chunk) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT entity_id IF NOT EXISTS
FOR (e:Entity) REQUIRE e.id IS UNIQUE;
CREATE CONSTRAINT community_id IF NOT EXISTS
FOR (m:Community) REQUIRE m.id IS UNIQUE;
CREATE FULLTEXT INDEX entity_name_fulltext IF NOT EXISTS
FOR (e:Entity) ON EACH [e.name];
