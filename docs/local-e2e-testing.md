# Local end-to-end testing

The current Python end-to-end flow is offline: a captured `.dlog` is parsed into
validated protocol packets, written to a USER0 pcap, and the configured database
schema is initialized. It does not dial or provision a physical terminal. Use the
existing C executable for live terminal tests until those application-level paths
have been ported.

## Run the offline flow

Follow [Python development setup](python-development.md), then run:

```sh
python -m unittest discover -s tests -v
```

`tests/test_cli_e2e.py` creates a temporary dialog log and SQLite database, invokes
the Python manager as a subprocess, and verifies the pcap header, packet bytes, and
initialized database tables. It also writes and replays an RX/TX UART transcript to
verify that generated logs retain packet direction. Temporary test data is removed
automatically. Path-collision tests verify that input transcripts survive identical,
symlink, and hard-link output paths.

To run only this flow:

```sh
python -m unittest discover -s tests -p 'test_cli_e2e.py' -v
```

## Run the MySQL integration test

The integration test writes one table row and removes that exact row afterwards.
It requires the `mysql` extra and the separate, disposable `mm_manager_test`
database. Do not point the test URL at a production or shared database.

With Docker installed, start a local MySQL 8.4 instance. Generate temporary local
credentials first:

```sh
export MM_MYSQL_ROOT_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
export MM_MYSQL_TEST_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"

docker run --detach \
  --name mm-manager-mysql \
  --publish 127.0.0.1:3306:3306 \
  --env MYSQL_ROOT_PASSWORD="$MM_MYSQL_ROOT_PASSWORD" \
  --env MYSQL_DATABASE=mm_manager_test \
  --env MYSQL_USER=mm_manager_test \
  --env MYSQL_PASSWORD="$MM_MYSQL_TEST_PASSWORD" \
  mysql:8.4
```

Wait for MySQL to accept connections:

```sh
until docker exec mm-manager-mysql \
  mysqladmin ping --host=127.0.0.1 --user=root \
  --password="$MM_MYSQL_ROOT_PASSWORD" --silent
do
  sleep 2
done
```

Configure the isolated test URL and run the test:

```sh
export MM_MANAGER_TEST_MYSQL_URL="mysql://mm_manager_test:${MM_MYSQL_TEST_PASSWORD}@127.0.0.1:3306/mm_manager_test"
python -m unittest discover -s tests -p 'test_mysql_integration.py' -v
```

Stop and remove the local database when finished:

```sh
docker rm --force mm-manager-mysql
unset MM_MYSQL_ROOT_PASSWORD MM_MYSQL_TEST_PASSWORD MM_MANAGER_TEST_MYSQL_URL
```

If port 3306 is already in use, publish another local port and use that port in
`MM_MANAGER_TEST_MYSQL_URL`.
