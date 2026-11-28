-- Esquema de Cassandra para FinTech Guard.
-- En Cassandra cada tabla se diseña para una consulta: la partition key indica
-- en qué partición vive el dato y las clustering keys el orden dentro de ella.

CREATE KEYSPACE IF NOT EXISTS fintech_guard
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- Req. 1 y 2: historial de una tarjeta (últimas 50 y ventana de tiempo)
CREATE TABLE IF NOT EXISTS fintech_guard.transactions_by_card (
  card_id text,
  transaction_timestamp timestamp,
  transaction_id text,
  account_id text,
  merchant_id text,
  merchant_name text,
  amount decimal,
  channel text,
  status text,
  risk_score int,
  PRIMARY KEY ((card_id), transaction_timestamp, transaction_id)
) WITH CLUSTERING ORDER BY (transaction_timestamp DESC, transaction_id ASC);

-- Req. 3: SPEI enviadas por una cuenta en un mes
CREATE TABLE IF NOT EXISTS fintech_guard.spei_sent_by_account_month (
  account_id text,
  transfer_month text,
  transfer_timestamp timestamp,
  transfer_id text,
  destination_account text,
  destination_bank text,
  amount decimal,
  concept text,
  risk_score int,
  PRIMARY KEY ((account_id, transfer_month), transfer_timestamp, transfer_id)
) WITH CLUSTERING ORDER BY (transfer_timestamp DESC, transfer_id ASC);

-- Req. 4: SPEI recibidas por una cuenta (partición por mes, como la de enviadas)
CREATE TABLE IF NOT EXISTS fintech_guard.spei_received_by_account_month (
  account_id text,
  received_month text,
  received_timestamp timestamp,
  transfer_id text,
  origin_account text,
  origin_bank text,
  amount decimal,
  risk_score int,
  PRIMARY KEY ((account_id, received_month), received_timestamp, transfer_id)
) WITH CLUSTERING ORDER BY (received_timestamp DESC, transfer_id ASC);

-- Req. 5: retiros en cajero de una cuenta
CREATE TABLE IF NOT EXISTS fintech_guard.atm_withdrawals_by_account (
  account_id text,
  withdrawal_timestamp timestamp,
  withdrawal_id text,
  card_id text,
  atm_id text,
  atm_city text,
  amount decimal,
  PRIMARY KEY ((account_id), withdrawal_timestamp, withdrawal_id)
) WITH CLUSTERING ORDER BY (withdrawal_timestamp DESC, withdrawal_id ASC);

-- Req. 6: inicios de sesión de un cliente
CREATE TABLE IF NOT EXISTS fintech_guard.logins_by_customer (
  customer_id text,
  login_timestamp timestamp,
  login_id text,
  device_id text,
  ip_address inet,
  city text,
  login_result text,
  PRIMARY KEY ((customer_id), login_timestamp, login_id)
) WITH CLUSTERING ORDER BY (login_timestamp DESC, login_id ASC);

-- Req. 7: alertas de fraude de un día y una severidad
CREATE TABLE IF NOT EXISTS fintech_guard.fraud_alerts_by_day_severity (
  alert_date date,
  severity text,
  alert_timestamp timestamp,
  alert_id text,
  rule_id text,
  entity_type text,
  entity_id text,
  customer_id text,
  risk_score int,
  PRIMARY KEY ((alert_date, severity), alert_timestamp, alert_id)
) WITH CLUSTERING ORDER BY (alert_timestamp DESC, alert_id ASC);

-- Req. 8: transacciones en un comercio durante un día
CREATE TABLE IF NOT EXISTS fintech_guard.transactions_by_merchant_day (
  merchant_id text,
  transaction_date date,
  transaction_timestamp timestamp,
  transaction_id text,
  card_id text,
  amount decimal,
  status text,
  risk_score int,
  PRIMARY KEY ((merchant_id, transaction_date), transaction_timestamp, transaction_id)
) WITH CLUSTERING ORDER BY (transaction_timestamp DESC, transaction_id ASC);
