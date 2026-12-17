-- Pick boba rows from pass1 output (local only, no network). Run: duckdb < select.sql
CREATE TABLE p AS SELECT *, len(list_filter(cuisine, lambda c: regexp_matches(lower(c), 'bubble|boba|tapioca|milk.?tea|pearl'))) > 0
  AND NOT list_contains(cuisine,'bubble_waffle') bt, map_extract(drinks,'bubble_tea')[1] IN ('yes','served') dbt FROM 'data/pass1.parquet';
-- chains where >=80% (and >=3) of locations are tagged boba
CREATE TABLE brands AS SELECT brand FROM p WHERE brand IS NOT NULL GROUP BY 1
  HAVING count(*) FILTER (bt OR dbt) >= 3 AND count(*) FILTER (bt OR dbt)/count(*) >= 0.8;
COPY (SELECT rg, idx, (bt OR coalesce(dbt,false)) tagged FROM p
      WHERE bt OR coalesce(dbt,false) OR brand IN (SELECT brand FROM brands)) TO 'data/selected.parquet';
