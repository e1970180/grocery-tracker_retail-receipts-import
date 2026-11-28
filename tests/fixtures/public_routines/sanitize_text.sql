-- pg_get_functiondef of public.sanitize_text(text) on the live server under
-- search_path = pg_catalog, read 2026-11-28 (common change entry 2026-11-28).
-- Exact bytes, raw control characters included: regenerate from the server's
-- pg_get_functiondef when common ships a new version; never edit by hand.
CREATE OR REPLACE FUNCTION public.sanitize_text(t text)
 RETURNS text
 LANGUAGE sql
 IMMUTABLE PARALLEL SAFE STRICT
RETURN btrim(regexp_replace(translate(translate(t, '­᠎​‌‍‎‏‪‫‬‭‮⁠⁢⁣⁤⁦⁧⁨⁩﻿'::text, ''::text), '	
                  　'::text, '                                                                                   '::text), ' {2,}'::text, ' '::text, 'g'::text), ' '::text)
