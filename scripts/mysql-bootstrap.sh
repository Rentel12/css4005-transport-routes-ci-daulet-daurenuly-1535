#!/bin/bash
set -euo pipefail

PREFIX="${RESOURCE_PREFIX:?RESOURCE_PREFIX required}"
REGION="${AWS_REGION:?AWS_REGION required}"
ROLE="${DB_ROLE:?DB_ROLE required}"
DATA_VOLUME_NAME="${DB_DATA_VOLUME_NAME:?DB_DATA_VOLUME_NAME required}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get upgrade -y
apt-get install -y mysql-server mysql-client curl nvme-cli python3-boto3 cron rsync snapd unattended-upgrades
if ! command -v aws >/dev/null; then snap install aws-cli --classic; fi
export PATH=/snap/bin:$PATH
if ! snap list amazon-ssm-agent >/dev/null 2>&1; then
  snap install amazon-ssm-agent --classic
fi
systemctl enable --now unattended-upgrades cron snap.amazon-ssm-agent.amazon-ssm-agent.service

volume_id=""
for attempt in $(seq 1 120); do
  volume_id="$(aws ec2 describe-volumes --region "$REGION" \
    --filters "Name=tag:Name,Values=$DATA_VOLUME_NAME" \
    --query 'Volumes[0].VolumeId' --output text)"
  [ -n "$volume_id" ] && [ "$volume_id" != "None" ] && break
  sleep 5
done
if [ -z "$volume_id" ] || [ "$volume_id" = "None" ]; then
  echo "Data volume $DATA_VOLUME_NAME was not attached within ten minutes" >&2
  exit 1
fi

serial="${volume_id//-/}"
device=""
for attempt in $(seq 1 120); do
  for candidate in /dev/nvme*n1; do
    [ -b "$candidate" ] || continue
    if nvme id-ctrl "$candidate" 2>/dev/null | grep -qi "$serial"; then
      device="$candidate"
      break
    fi
  done
  [ -n "$device" ] && break
  sleep 5
done
if [ -z "$device" ]; then
  echo "Could not map EBS volume $volume_id to an NVMe device" >&2
  exit 1
fi

if ! blkid "$device" >/dev/null 2>&1; then
  mkfs.ext4 -F "$device"
fi
mkdir -p /mnt/mysql-ebs /var/lib/mysql
mount "$device" /mnt/mysql-ebs
systemctl stop mysql
if [ ! -d /mnt/mysql-ebs/mysql ]; then
  rsync -aHAX /var/lib/mysql/ /mnt/mysql-ebs/
fi
sync
umount /mnt/mysql-ebs
uuid="$(blkid -s UUID -o value "$device")"
grep -q "$uuid" /etc/fstab || echo "UUID=$uuid /var/lib/mysql ext4 defaults 0 2" >> /etc/fstab
mount /var/lib/mysql
chown -R mysql:mysql /var/lib/mysql

sed -i -E 's/^[[:space:]]*bind-address[[:space:]]*=.*/bind-address = 0.0.0.0/' /etc/mysql/mysql.conf.d/mysqld.cnf
server_id=1
if [ "$ROLE" = "replica" ]; then server_id=2; fi
cat > /etc/mysql/mysql.conf.d/99-transport-routes.cnf <<MYSQL_CNF
[mysqld]
bind-address=0.0.0.0
server-id=$server_id
log_bin=/var/log/mysql/mysql-bin.log
binlog_format=ROW
gtid_mode=ON
enforce_gtid_consistency=ON
log_replica_updates=ON
relay_log=/var/log/mysql/mysql-relay-bin
MYSQL_CNF
if [ "$ROLE" = "replica" ]; then
  printf 'read_only=ON\n' >> /etc/mysql/mysql.conf.d/99-transport-routes.cnf
fi
systemctl start mysql
systemctl enable mysql

for attempt in $(seq 1 60); do
  mysqladmin ping --silent && break
  sleep 5
done

get_parameter() {
  aws ssm get-parameter --region "$REGION" --name "/$PREFIX/mysql/$1" \
    --with-decryption --query Parameter.Value --output text
}

ADMIN_PW="$(get_parameter admin)"
RW_PW="$(get_parameter app_rw)"
RO_PW="$(get_parameter app_ro)"
REPL_PW="$(get_parameter replication)"

if [ ! -f /root/.my.cnf ]; then
  mysql -uroot <<SQL
SET SESSION sql_log_bin=0;
ALTER USER 'root'@'localhost' IDENTIFIED BY '$ADMIN_PW';
SQL
  umask 077
  cat > /root/.my.cnf <<MYSQL_CNF
[client]
user=root
password=$ADMIN_PW
MYSQL_CNF
  chmod 600 /root/.my.cnf
fi

if ! mysql -NBe "SELECT COUNT(*) FROM mysql.component WHERE component_urn='file://component_validate_password'" | grep -q '^1$'; then
  mysql -e "SET SESSION sql_log_bin=0; INSTALL COMPONENT 'file://component_validate_password'"
fi
mysql -e "SET PERSIST validate_password.length=12; SET PERSIST validate_password.policy='LOW';"

if [ "$ROLE" = "primary" ]; then
  mysql <<SQL
CREATE DATABASE IF NOT EXISTS campus;
CREATE TABLE IF NOT EXISTS campus.items (
  id INT PRIMARY KEY AUTO_INCREMENT,
  title VARCHAR(200) NOT NULL,
  description TEXT NOT NULL,
  created_at DATETIME NOT NULL,
  attachment_key VARCHAR(300),
  attachment_name VARCHAR(200),
  attachment_type VARCHAR(100)
) ENGINE=InnoDB;
CREATE USER IF NOT EXISTS 'admin'@'localhost' IDENTIFIED BY '$ADMIN_PW';
CREATE USER IF NOT EXISTS 'app_rw'@'10.184.16.%' IDENTIFIED BY '$RW_PW';
CREATE USER IF NOT EXISTS 'app_rw'@'10.184.17.%' IDENTIFIED BY '$RW_PW';
CREATE USER IF NOT EXISTS 'app_ro'@'10.184.16.%' IDENTIFIED BY '$RO_PW';
CREATE USER IF NOT EXISTS 'app_ro'@'10.184.17.%' IDENTIFIED BY '$RO_PW';
CREATE USER IF NOT EXISTS 'repl'@'10.184.32.%' IDENTIFIED BY '$REPL_PW';
CREATE USER IF NOT EXISTS 'repl'@'10.184.33.%' IDENTIFIED BY '$REPL_PW';
GRANT ALL PRIVILEGES ON campus.* TO 'admin'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE ON campus.* TO 'app_rw'@'10.184.16.%';
GRANT SELECT, INSERT, UPDATE, DELETE ON campus.* TO 'app_rw'@'10.184.17.%';
GRANT SELECT ON campus.* TO 'app_ro'@'10.184.16.%';
GRANT SELECT ON campus.* TO 'app_ro'@'10.184.17.%';
GRANT REPLICATION SLAVE ON *.* TO 'repl'@'10.184.32.%';
GRANT REPLICATION SLAVE ON *.* TO 'repl'@'10.184.33.%';
FLUSH PRIVILEGES;
SQL
  metadata_token="$(curl -fsS -X PUT -H 'X-aws-ec2-metadata-token-ttl-seconds: 21600' http://169.254.169.254/latest/api/token)"
  instance_ip="$(curl -fsS -H "X-aws-ec2-metadata-token: $metadata_token" http://169.254.169.254/latest/meta-data/local-ipv4)"
  aws ssm put-parameter --region "$REGION" --name "/$PREFIX/mysql/primary-private-ip" \
    --type String --value "$instance_ip" --overwrite
else
  ssm_error="$(mktemp)"
  for attempt in $(seq 1 120); do
    if primary_ip="$(aws ssm get-parameter --region "$REGION" --name "/$PREFIX/mysql/primary-private-ip" \
      --query Parameter.Value --output text 2>"$ssm_error")"; then
      [ -n "$primary_ip" ] && [ "$primary_ip" != "None" ] && break
    elif grep -q "ParameterNotFound" "$ssm_error"; then
      sleep 10
      continue
    else
      cat "$ssm_error" >&2
      rm -f "$ssm_error"
      exit 1
    fi
    sleep 10
  done
  rm -f "$ssm_error"
  if [ -z "${primary_ip:-}" ] || [ "$primary_ip" = "None" ]; then
    echo "Primary MySQL address was not published to SSM" >&2
    exit 1
  fi
  mysql -e "CHANGE REPLICATION SOURCE TO SOURCE_HOST='$primary_ip', SOURCE_USER='repl', SOURCE_PASSWORD='$REPL_PW', SOURCE_SSL=1, SOURCE_AUTO_POSITION=1; SET PERSIST super_read_only=ON; START REPLICA;"
fi

cat > /etc/cron.d/transport-routes-db <<CRON
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/snap/bin
RESOURCE_PREFIX=$PREFIX
AWS_REGION=$REGION
BUCKET=$PREFIX-data
BACKUP_RETENTION_DAYS=$RETENTION_DAYS
DB_DATA_VOLUME_NAME=$DATA_VOLUME_NAME
15 * * * * root /usr/local/sbin/transport-routes-snapshot >> /var/log/transport-routes-snapshots.log 2>&1
CRON
if [ "$ROLE" = "primary" ]; then
  echo "15 * * * * root /usr/local/sbin/transport-routes-logical-backup >> /var/log/transport-routes-backups.log 2>&1" >> /etc/cron.d/transport-routes-db
fi
chmod 644 /etc/cron.d/transport-routes-db
systemctl restart cron
unset ADMIN_PW RW_PW RO_PW REPL_PW
echo "MySQL $ROLE bootstrap complete; replication/backup/snapshot status must still be verified"
