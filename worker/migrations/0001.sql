-- A fresh database and key per wave. Never load the offline mapping here.
CREATE TABLE tickets (
  digest TEXT PRIMARY KEY CHECK (length(digest) = 64 AND digest NOT GLOB '*[^0-9a-f]*'),
  valid_from INTEGER NOT NULL CHECK (valid_from >= 0),
  valid_until INTEGER NOT NULL CHECK (valid_until > valid_from)
) STRICT, WITHOUT ROWID;
CREATE INDEX ticket_expiry ON tickets(valid_until);

CREATE TABLE redemptions (
  digest TEXT PRIMARY KEY REFERENCES tickets(digest) ON DELETE CASCADE,
  receipt TEXT NOT NULL UNIQUE CHECK (length(receipt) = 32 AND receipt NOT GLOB '*[^0-9a-f]*')
) STRICT, WITHOUT ROWID;

CREATE TABLE evidence (
  receipt TEXT PRIMARY KEY REFERENCES redemptions(receipt) ON DELETE CASCADE,
  observation TEXT NOT NULL CHECK (
    json_valid(observation) AND json_extract(observation, '$.version') IS 1
    AND json_array_length(observation, '$.groups') IS 5
  )
) STRICT, WITHOUT ROWID;

CREATE TABLE quality (
  receipt TEXT PRIMARY KEY REFERENCES redemptions(receipt) ON DELETE CASCADE,
  received_at INTEGER NOT NULL CHECK (received_at >= 0),
  freshness TEXT NOT NULL CHECK (freshness IN ('fresh', 'present', 'unverified')),
  address_tag TEXT CHECK (length(address_tag) = 64 AND address_tag NOT GLOB '*[^0-9a-f]*'),
  operator_tag TEXT CHECK (length(operator_tag) = 64 AND operator_tag NOT GLOB '*[^0-9a-f]*')
) STRICT, WITHOUT ROWID;
CREATE INDEX visit_expiry ON quality(received_at);

CREATE TABLE consents (
  receipt TEXT PRIMARY KEY REFERENCES redemptions(receipt) ON DELETE CASCADE,
  revision TEXT NOT NULL CHECK (revision = 'study-v1'),
  canvas INTEGER NOT NULL CHECK (canvas IN (0, 1))
) STRICT, WITHOUT ROWID;
