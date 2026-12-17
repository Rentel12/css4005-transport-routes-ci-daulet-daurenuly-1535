#!/bin/bash
set -euo pipefail

PREFIX="${RESOURCE_PREFIX:-ci-daulet-daurenuly-1535}"
REGION="${AWS_REGION:-us-east-1}"
ADMIN_PW="$(aws ssm get-parameter --region "$REGION" --name "/$PREFIX/mysql/admin" --with-decryption --query Parameter.Value --output text)"
RW_PW="$(aws ssm get-parameter --region "$REGION" --name "/$PREFIX/mysql/app_rw" --with-decryption --query Parameter.Value --output text)"
RO_PW="$(aws ssm get-parameter --region "$REGION" --name "/$PREFIX/mysql/app_ro" --with-decryption --query Parameter.Value --output text)"
REPL_PW="$(aws ssm get-parameter --region "$REGION" --name "/$PREFIX/mysql/replication" --with-decryption --query Parameter.Value --output text)"

install_component='INSTALL COMPONENT "file://component_validate_password";'
mysql -uroot <<SQL
$install_component
SET GLOBAL validate_password.length = 12;
SET GLOBAL validate_password.policy = 'LOW';
CREATE DATABASE IF NOT EXISTS campus;
CREATE USER IF NOT EXISTS 'admin'@'%' IDENTIFIED BY '$ADMIN_PW';
CREATE USER IF NOT EXISTS 'app_rw'@'%' IDENTIFIED BY '$RW_PW';
CREATE USER IF NOT EXISTS 'app_ro'@'%' IDENTIFIED BY '$RO_PW';
CREATE USER IF NOT EXISTS 'repl'@'%' IDENTIFIED BY '$REPL_PW';
GRANT ALL PRIVILEGES ON campus.* TO 'admin'@'%';
GRANT SELECT,INSERT,UPDATE,DELETE ON campus.* TO 'app_rw'@'%';
GRANT SELECT ON campus.* TO 'app_ro'@'%';
GRANT REPLICATION SLAVE ON *.* TO 'repl'@'%';
FLUSH PRIVILEGES;
SQL

unset ADMIN_PW RW_PW RO_PW REPL_PW
