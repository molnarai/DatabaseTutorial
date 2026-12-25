# PostgreSQL 18 with the extensions used in chapters 5 and 7.
FROM postgres:18.7-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      postgresql-18-pgvector postgresql-18-postgis-3 postgresql-18-age \
 && rm -rf /var/lib/apt/lists/*
COPY init.sql /docker-entrypoint-initdb.d/10-tutorial.sql
