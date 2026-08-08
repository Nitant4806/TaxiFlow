-- Week 5 — Data quality audit table
-- Every DQ check logs expected vs actual + pass/fail for auditability.
-- Run via:  psql -U postgres -d taxiflow -f sql/ddl/02_quality_audit.sql

DROP TABLE IF EXISTS data_quality_audit CASCADE;

CREATE TABLE data_quality_audit (
    audit_id     BIGSERIAL   PRIMARY KEY,
    run_id       BIGINT,                          -- FK -> load_runs.run_id (soft)
    check_name   VARCHAR(100) NOT NULL,           -- e.g. completeness_fare_amount
    layer        VARCHAR(20)  NOT NULL,           -- 'staging' | 'warehouse'
    table_name   VARCHAR(100) NOT NULL,
    rule_type    VARCHAR(30)  NOT NULL,           -- completeness|uniqueness|referential_integrity|range|business
    expected     TEXT,
    actual       TEXT,
    passed       BOOLEAN      NOT NULL,
    message      TEXT,
    checked_at   TIMESTAMP    NOT NULL DEFAULT now()
);

CREATE INDEX idx_dq_audit_table ON data_quality_audit (table_name, checked_at);
