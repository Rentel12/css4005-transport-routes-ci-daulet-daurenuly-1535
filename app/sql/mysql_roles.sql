-- Reference grants only. scripts/mysql-bootstrap.sh creates scoped accounts from SSM.
GRANT ALL PRIVILEGES ON campus.* TO 'admin'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE ON campus.* TO 'app_rw'@'10.184.16.%';
GRANT SELECT, INSERT, UPDATE, DELETE ON campus.* TO 'app_rw'@'10.184.17.%';
GRANT SELECT ON campus.* TO 'app_ro'@'10.184.16.%';
GRANT SELECT ON campus.* TO 'app_ro'@'10.184.17.%';
GRANT REPLICATION SLAVE ON *.* TO 'repl'@'10.184.32.%';
GRANT REPLICATION SLAVE ON *.* TO 'repl'@'10.184.33.%';
