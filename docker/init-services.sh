#!/bin/sh
(
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    --set "identity_password=$IDENTITY_DB_PASSWORD" \
    --set "catalog_password=$CATALOG_DB_PASSWORD" \
    --set "learning_password=$LEARNING_DB_PASSWORD" <<'SQL'
CREATE ROLE contentica_identity LOGIN PASSWORD :'identity_password';
CREATE ROLE contentica_catalog LOGIN PASSWORD :'catalog_password';
CREATE ROLE contentica_learning LOGIN PASSWORD :'learning_password';

CREATE DATABASE contentica_identity OWNER contentica_identity ENCODING 'UTF8';
CREATE DATABASE contentica_catalog OWNER contentica_catalog ENCODING 'UTF8';
CREATE DATABASE contentica_learning OWNER contentica_learning ENCODING 'UTF8';

REVOKE CONNECT ON DATABASE contentica_identity, contentica_catalog, contentica_learning FROM PUBLIC;
SQL
)
