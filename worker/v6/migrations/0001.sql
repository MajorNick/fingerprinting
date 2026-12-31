-- Dedicated, short-lived V6 queue. No labels, address tags or raw codes.
-- One installation marker independent of all panel, ticket and observation data.
-- It survives deletion of every study row so a different empty DB cannot attest to cleanup.
CREATE TABLE v6_intake (
  singleton INTEGER PRIMARY KEY CHECK(singleton=1),
  installation TEXT NOT NULL CHECK(length(installation)=32 AND installation NOT GLOB '*[^0-9a-f]*'),
  cycle TEXT NOT NULL CHECK(length(cycle)=32 AND cycle NOT GLOB '*[^0-9a-f]*')
) STRICT, WITHOUT ROWID;

INSERT INTO v6_intake VALUES(1,lower(hex(randomblob(16))),lower(hex(randomblob(16))));

CREATE TABLE tickets (
  digest TEXT PRIMARY KEY CHECK(length(digest)=64 AND digest NOT GLOB '*[^0-9a-f]*'),
  nonce TEXT NOT NULL CHECK(length(nonce)=32 AND nonce NOT GLOB '*[^0-9a-f]*'),
  build TEXT NOT NULL CHECK(length(build)=64 AND build NOT GLOB '*[^0-9a-f]*'),
  binding TEXT NOT NULL CHECK(length(binding)=64 AND binding NOT GLOB '*[^0-9a-f]*'),
  valid_from INTEGER NOT NULL CHECK(valid_from>=0),
  valid_until INTEGER NOT NULL CHECK(valid_until-valid_from BETWEEN 1 AND 900),
  marker TEXT NOT NULL CHECK(marker IN ('fresh','reload')),
  android INTEGER NOT NULL CHECK(android IN (0,1)),
  limited INTEGER NOT NULL CHECK(limited IN (0,1)),
  revoked_at INTEGER CHECK(revoked_at IS NULL OR revoked_at>=valid_from)
) STRICT, WITHOUT ROWID;

CREATE TABLE redemptions (
  digest TEXT PRIMARY KEY REFERENCES tickets(digest) ON DELETE CASCADE,
  receipt TEXT NOT NULL UNIQUE CHECK(length(receipt)=32 AND receipt NOT GLOB '*[^0-9a-f]*'),
  accepted_at INTEGER NOT NULL CHECK(accepted_at>0),
  signature TEXT NOT NULL CHECK(length(signature)=64 AND signature NOT GLOB '*[^0-9a-f]*')
) STRICT, WITHOUT ROWID;

CREATE TABLE evidence (
  receipt TEXT PRIMARY KEY REFERENCES redemptions(receipt) ON DELETE CASCADE,
  observation TEXT NOT NULL CHECK(json_valid(observation) AND json_extract(observation,'$.version') IS 6
    AND json_type(observation,'$.fields') IS 'object')
) STRICT, WITHOUT ROWID;

CREATE TABLE quality (
  receipt TEXT PRIMARY KEY REFERENCES redemptions(receipt) ON DELETE CASCADE,
  marker TEXT NOT NULL CHECK(marker IN ('fresh','reload')),
  phase TEXT NOT NULL CHECK(phase IN ('complete','module_timeout','reading_timeout','module_error')),
  storage TEXT NOT NULL CHECK(json_valid(storage) AND json_type(storage) IS 'object')
) STRICT, WITHOUT ROWID;

CREATE TABLE consents (
  receipt TEXT PRIMARY KEY REFERENCES redemptions(receipt) ON DELETE CASCADE,
  revision TEXT NOT NULL CHECK(revision='study-v6'),
  accepted INTEGER NOT NULL CHECK(accepted=1),
  android_major INTEGER NOT NULL CHECK(android_major IN (0,1))
) STRICT, WITHOUT ROWID;

-- Invalidate earlier issue statements even when the deleted ticket has not expired.
CREATE TRIGGER v6_after_cleanup AFTER DELETE ON tickets
BEGIN
  UPDATE v6_intake SET cycle=lower(hex(randomblob(16))) WHERE singleton=1;
END;
