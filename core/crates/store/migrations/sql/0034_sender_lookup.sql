-- 0034 (unit S1, 24 Nov 2026): two lookups for the filing of each arriving mail (smart-inbox load.rs `sender_history`), which walked the whole
-- mail table per mail (owner's iPhone, first fetch: 8,294 of the filing worker's 9,028 ms in 60 s).
-- 1. message_by_sender_lower: "how many mails came from this address before this time" is a search of this index, not a walk of message.
-- 2. sent_recipient: every address the owner wrote to (lowercased), with the earliest time he did. "Did the owner write to this address
--    before this time" is one key lookup. It holds exactly what the old statement read: mails whose from_address is an account's address
--    (exact, as `IN (SELECT address FROM account)` compares), their to_json recipients only (never cc or bcc), lower(value) as the key.
--    The triggers below keep it on every write of a mail or an account, whatever path writes it; a deleted or changed sent mail that held
--    an address's earliest time makes that address's time read again from the mail table.
-- Additive: no existing table, column or row changes. Both can be rebuilt from the mail table: the index by dropping and creating it, the
-- table by its DELETE and the INSERT below (the statement the account triggers run). Reversal: 0034_sender_lookup.down.sql.
-- No new row in docs/DATA-MAP.md (the lead's rulings, 24 Nov 2026; a row needs a contract type): the table is derived from message, so the
-- message record's row names sent_recipient as a second table of that record.
CREATE INDEX IF NOT EXISTS message_by_sender_lower ON message (lower(from_address), received_at_ms);

CREATE TABLE IF NOT EXISTS sent_recipient (
  address TEXT PRIMARY KEY NOT NULL,
  first_ms INTEGER NOT NULL
);

-- The fill from the mails already stored (the rebuild statement).
DELETE FROM sent_recipient;
INSERT INTO sent_recipient (address, first_ms)
  SELECT lower(j.value), min(s.received_at_ms) FROM message s, json_each(s.to_json) j
   WHERE s.from_address IN (SELECT address FROM account) AND lower(j.value) IS NOT NULL
   GROUP BY lower(j.value);

-- A mail the owner sent is saved: each recipient's earliest time is this one or the one kept.
CREATE TRIGGER IF NOT EXISTS sent_recipient_on_insert AFTER INSERT ON message
  WHEN new.from_address IN (SELECT address FROM account)
BEGIN
  INSERT INTO sent_recipient (address, first_ms)
    SELECT lower(j.value), new.received_at_ms FROM json_each(new.to_json) j WHERE lower(j.value) IS NOT NULL
    ON CONFLICT (address) DO UPDATE SET first_ms = min(first_ms, excluded.first_ms);
END;

-- A mail the owner sent goes: an address whose earliest time was this mail's reads it again from the mail left (or goes when none is left).
-- The CASE reads the mail table only for those addresses.
CREATE TRIGGER IF NOT EXISTS sent_recipient_on_delete AFTER DELETE ON message
  WHEN old.from_address IN (SELECT address FROM account)
BEGIN
  DELETE FROM sent_recipient
   WHERE address IN (SELECT lower(k.value) FROM json_each(old.to_json) k)
     AND CASE WHEN first_ms = old.received_at_ms THEN NOT EXISTS (
           SELECT 1 FROM message s, json_each(s.to_json) j
            WHERE s.from_address IN (SELECT address FROM account) AND lower(j.value) = sent_recipient.address) ELSE 0 END;
  UPDATE sent_recipient SET first_ms = (
           SELECT min(s.received_at_ms) FROM message s, json_each(s.to_json) j
            WHERE s.from_address IN (SELECT address FROM account) AND lower(j.value) = sent_recipient.address)
   WHERE address IN (SELECT lower(k.value) FROM json_each(old.to_json) k) AND first_ms = old.received_at_ms;
END;

-- A mail's sender, recipients or time change: the old values as a delete, then the new ones as a save.
CREATE TRIGGER IF NOT EXISTS sent_recipient_on_update AFTER UPDATE OF from_address, to_json, received_at_ms ON message
BEGIN
  DELETE FROM sent_recipient
   WHERE old.from_address IN (SELECT address FROM account)
     AND address IN (SELECT lower(k.value) FROM json_each(old.to_json) k)
     AND CASE WHEN first_ms = old.received_at_ms THEN NOT EXISTS (
           SELECT 1 FROM message s, json_each(s.to_json) j
            WHERE s.from_address IN (SELECT address FROM account) AND lower(j.value) = sent_recipient.address) ELSE 0 END;
  UPDATE sent_recipient SET first_ms = (
           SELECT min(s.received_at_ms) FROM message s, json_each(s.to_json) j
            WHERE s.from_address IN (SELECT address FROM account) AND lower(j.value) = sent_recipient.address)
   WHERE old.from_address IN (SELECT address FROM account)
     AND address IN (SELECT lower(k.value) FROM json_each(old.to_json) k) AND first_ms = old.received_at_ms;
  INSERT INTO sent_recipient (address, first_ms)
    SELECT lower(j.value), new.received_at_ms FROM json_each(new.to_json) j
     WHERE new.from_address IN (SELECT address FROM account) AND lower(j.value) IS NOT NULL
    ON CONFLICT (address) DO UPDATE SET first_ms = min(first_ms, excluded.first_ms);
END;

-- The owner's own addresses change (an account is added, removed or renamed): which mails are his changes, so the table is rebuilt (rare).
CREATE TRIGGER IF NOT EXISTS sent_recipient_on_account_insert AFTER INSERT ON account
BEGIN
  DELETE FROM sent_recipient;
  INSERT INTO sent_recipient (address, first_ms)
    SELECT lower(j.value), min(s.received_at_ms) FROM message s, json_each(s.to_json) j
     WHERE s.from_address IN (SELECT address FROM account) AND lower(j.value) IS NOT NULL
     GROUP BY lower(j.value);
END;

CREATE TRIGGER IF NOT EXISTS sent_recipient_on_account_delete AFTER DELETE ON account
BEGIN
  DELETE FROM sent_recipient;
  INSERT INTO sent_recipient (address, first_ms)
    SELECT lower(j.value), min(s.received_at_ms) FROM message s, json_each(s.to_json) j
     WHERE s.from_address IN (SELECT address FROM account) AND lower(j.value) IS NOT NULL
     GROUP BY lower(j.value);
END;

CREATE TRIGGER IF NOT EXISTS sent_recipient_on_account_address AFTER UPDATE OF address ON account
BEGIN
  DELETE FROM sent_recipient;
  INSERT INTO sent_recipient (address, first_ms)
    SELECT lower(j.value), min(s.received_at_ms) FROM message s, json_each(s.to_json) j
     WHERE s.from_address IN (SELECT address FROM account) AND lower(j.value) IS NOT NULL
     GROUP BY lower(j.value);
END;
