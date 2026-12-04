-- Runs once, on first start of an empty database volume.
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- One row per telemetry message: the 4 Edge features (contract order) + temperature + crack gauge.
CREATE TABLE IF NOT EXISTS telemetry (
  ts        timestamptz NOT NULL,
  bldg      text        NOT NULL,
  t_c       real,
  crack_mm  real,
  rms_g     real,
  peak_g    real,
  crest     real,
  f_hz      real
);
SELECT create_hypertable('telemetry', 'ts', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS telemetry_bldg_ts ON telemetry (bldg, ts DESC);

-- Fog decisions: structural state (0 normal / 1 surveillance / 2 danger), shock, sensor fault.
CREATE TABLE IF NOT EXISTS alerts (
  id     bigserial PRIMARY KEY,
  ts     timestamptz NOT NULL DEFAULT now(),
  bldg   text NOT NULL,
  kind   text NOT NULL,
  state  smallint,
  detail jsonb
);
CREATE INDEX IF NOT EXISTS alerts_bldg_ts ON alerts (bldg, ts DESC);