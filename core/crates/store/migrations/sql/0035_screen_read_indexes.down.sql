-- Reversal of 0035: the three indexes go. Nothing else held them: the tables keep every row. The code of 0035 names
-- message_prepared_time_limit in `prepared_missing` (INDEXED BY), so a database reverted below 35 is read by the code before it.
DROP INDEX IF EXISTS message_unread_inbox;
DROP INDEX IF EXISTS message_prepared_time_limit;
DROP INDEX IF EXISTS message_bodied;
