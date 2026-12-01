-- 0035 (unit S4.3, the lead's ruling, 24 Nov 2026): two reads the owner's iPhone timed over the budget (build a75389db7: prepared_missing
-- up to 747 ms, account_summaries 142 ms) read every mail row of a folder from the mail table (the columns they test, body_text, body_html,
-- read, archived and muted, sit after the body in the row, so each row cost its body's pages), and prepared_missing also read the text of
-- every engine record of the folder (instr over the whole JSON). Each index below holds only what its read needs:
-- 1. message_bodied (store realcore.rs `prepared_missing`): the mail with a UID and a body, by account and folder, newest first, with its
--    id, its UID and the body test as an indexed expression, so SQLite answers the statement's mail side from the index alone.
-- 2. message_prepared_time_limit (`prepared_missing`): only the engine records stopped by the time limit (rare), so "stopped by the time
--    limit" is a key search of a small index and no other record's text is read; "no record" is a search of the record table's own key.
-- 3. message_unread_inbox (store realcore.rs `account_summaries`): the unread, visible-folder mail (INBOX, not archived, not muted) by
--    account, with its id for the snooze test.
-- Additive: no table, column or row changes; each can be dropped and made again from its table. Reversal: 0035_screen_read_indexes.down.sql.
-- Cost: one entry per mail with a UID and a body (account, folder, time, id, UID, one flag), one per unread inbox mail and one per record
-- stopped by the time limit; each write of such a row updates its entry. The first open after the update reads every mail row and every
-- engine record once to build them.
CREATE INDEX IF NOT EXISTS message_bodied ON message (account_id, folder, received_at_ms DESC, id, remote_id, (body_text IS NOT NULL OR body_html IS NOT NULL))
  WHERE remote_id IS NOT NULL AND (body_text IS NOT NULL OR body_html IS NOT NULL);

CREATE INDEX IF NOT EXISTS message_prepared_time_limit ON message_prepared (message_id)
  WHERE instr(prepared, 'time limit reached') > 0;

CREATE INDEX IF NOT EXISTS message_unread_inbox ON message (account_id, folder, read, archived, muted, id)
  WHERE folder = 'INBOX' AND read = 0 AND archived = 0 AND muted = 0;
