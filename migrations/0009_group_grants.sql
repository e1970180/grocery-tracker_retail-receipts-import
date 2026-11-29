-- Every right this project gives on its objects goes to one of its four no-login groups, granted
-- here explicitly; logins get rights only by membership. The admin creates the groups before this
-- migration runs, so a server without them fails here instead of granting to nobody.
--
-- A later CREATE OR REPLACE of a routine below must restate SECURITY DEFINER and the pinned
-- search_path, which it would otherwise silently drop, and every new routine must revoke
-- EXECUTE from PUBLIC itself: the REVOKE here covers only the routines that exist now.

GRANT USAGE ON SCHEMA retail_receipts_import
    TO "receipts-import_writer", "receipts-import_reader", "receipts-import_editor";
GRANT USAGE ON SCHEMA resolver_v1 TO "receipts-import_feed_reader", "receipts-import_reader";

-- The service reads receipts for its duplicate checks and only inserts everywhere else.
GRANT SELECT ON retail_receipts_import.receipts TO "receipts-import_writer";
GRANT INSERT ON retail_receipts_import.receipts TO "receipts-import_writer";
GRANT INSERT ON retail_receipts_import.receipt_lines TO "receipts-import_writer";
GRANT INSERT ON retail_receipts_import.receipt_settlements TO "receipts-import_writer";
GRANT INSERT ON retail_receipts_import.receipt_feed TO "receipts-import_writer";
GRANT USAGE ON SEQUENCE retail_receipts_import.receipt_feed_seq_seq TO "receipts-import_writer";
-- The line trigger runs with the writer's rights and computes the key through this function.
GRANT EXECUTE ON FUNCTION retail_receipts_import.item_key(text, text) TO "receipts-import_writer";

GRANT SELECT ON resolver_v1.feed TO "receipts-import_feed_reader";
GRANT SELECT ON resolver_v1.receipts TO "receipts-import_feed_reader";
GRANT SELECT ON resolver_v1.receipt_lines TO "receipts-import_feed_reader";
GRANT SELECT ON resolver_v1.receipt_settlements TO "receipts-import_feed_reader";

-- Everything a person may look at, except the migrations ledger.
GRANT SELECT ON retail_receipts_import.receipts TO "receipts-import_reader";
GRANT SELECT ON retail_receipts_import.receipt_lines TO "receipts-import_reader";
GRANT SELECT ON retail_receipts_import.receipt_settlements TO "receipts-import_reader";
GRANT SELECT ON retail_receipts_import.receipt_feed TO "receipts-import_reader";
GRANT SELECT ON resolver_v1.feed TO "receipts-import_reader";
GRANT SELECT ON resolver_v1.receipts TO "receipts-import_reader";
GRANT SELECT ON resolver_v1.receipt_lines TO "receipts-import_reader";
GRANT SELECT ON resolver_v1.receipt_settlements TO "receipts-import_reader";

-- Curation goes only through the procedures, which also write the feed events consumers follow.
GRANT EXECUTE ON PROCEDURE retail_receipts_import.delete_receipt(uuid) TO "receipts-import_editor";
GRANT EXECUTE ON PROCEDURE retail_receipts_import.delete_receipt(text, timestamptz)
    TO "receipts-import_editor";
GRANT EXECUTE ON PROCEDURE retail_receipts_import.update_line_printed_text(uuid, text)
    TO "receipts-import_editor";
GRANT EXECUTE ON PROCEDURE retail_receipts_import.update_line_printed_text(uuid, integer, text)
    TO "receipts-import_editor";

REVOKE ALL ON ALL ROUTINES IN SCHEMA retail_receipts_import FROM PUBLIC;

-- The procedures write tables the editor cannot write, and item_key calls common's routines that
-- no project group reaches, so these run as the owner. Their bodies name every object with its
-- schema, which is what makes the narrow search_path safe. The trigger function keeps the
-- caller's rights: the writer already holds everything it touches.
ALTER FUNCTION retail_receipts_import.item_key(text, text)
    SECURITY DEFINER SET search_path = pg_catalog, pg_temp;
ALTER PROCEDURE retail_receipts_import.delete_receipt(uuid)
    SECURITY DEFINER SET search_path = pg_catalog, pg_temp;
ALTER PROCEDURE retail_receipts_import.delete_receipt(text, timestamptz)
    SECURITY DEFINER SET search_path = pg_catalog, pg_temp;
ALTER PROCEDURE retail_receipts_import.update_line_printed_text(uuid, text)
    SECURITY DEFINER SET search_path = pg_catalog, pg_temp;
ALTER PROCEDURE retail_receipts_import.update_line_printed_text(uuid, integer, text)
    SECURITY DEFINER SET search_path = pg_catalog, pg_temp;
