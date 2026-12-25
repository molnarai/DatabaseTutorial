-- Tutorial tables live in schema "uni" (small data set) and "big" (generated data set).
CREATE SCHEMA uni;
ALTER DATABASE tutorial SET search_path = uni, public;
CREATE EXTENSION IF NOT EXISTS pg_stat_statements SCHEMA public;
