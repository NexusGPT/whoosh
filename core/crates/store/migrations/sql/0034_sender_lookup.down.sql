-- Reversal of 0034: the triggers, the table of the addresses the owner wrote to and the lowercase sender index go. Nothing else held them:
-- the mail table keeps every row, and the filing reads the old way's answers from it again (slower, the same answers).
DROP TRIGGER IF EXISTS sent_recipient_on_account_address;
DROP TRIGGER IF EXISTS sent_recipient_on_account_delete;
DROP TRIGGER IF EXISTS sent_recipient_on_account_insert;
DROP TRIGGER IF EXISTS sent_recipient_on_update;
DROP TRIGGER IF EXISTS sent_recipient_on_delete;
DROP TRIGGER IF EXISTS sent_recipient_on_insert;
DROP TABLE IF EXISTS sent_recipient;
DROP INDEX IF EXISTS message_by_sender_lower;
