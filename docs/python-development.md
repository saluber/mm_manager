# Python development setup

This guide sets up the current Python package and its offline tests. The Python port
is incremental: packet framing, dialog-log parsing, pcap output, and database table
storage are available. Live modem sessions, provisioning workflows, accounting
records, and the standalone C utilities are not yet ported.

## Requirements

- Python 3.10 or newer
- Git
- Optional: a local MySQL server and `mysql-connector-python` for MySQL integration

## Create an environment

From the repository root:

```sh
python3 -m venv .venv
```

Activate it:

```sh
# Linux or macOS
source .venv/bin/activate

# PowerShell
.venv\Scripts\Activate.ps1
```

Install the package. Add the MySQL extra when you plan to run the MySQL integration
test:

```sh
python -m pip install --upgrade pip
python -m pip install .
python -m pip install '.[mysql]'  # Optional
```

The Python package lives under `src/mm_manager/` to avoid colliding with the C
executable named `mm_manager` at the repository root.

Run the automated suite:

```sh
python -m unittest discover -s tests -v
```

The MySQL integration test is skipped unless `MM_MANAGER_TEST_MYSQL_URL` is set. It
only accepts the dedicated database name `mm_manager_test`.

## SQLite quick check

SQLite is included with Python and is the default backend:

```sh
python -m mm_manager.manager \
  -f path/to/session.dlog \
  -p /tmp/session.pcap \
  --database-url sqlite:////tmp/mm_manager_test.db
```

The manager command currently validates the dialog stream, writes received protocol
frames to a USER0 pcap, and initializes the SQLite table and ROM-version schemas.
It does not emulate the C manager's terminal-message responses or provision a phone.
Live modem mode (`-m`) exits with an explicit unsupported message.

The standalone converter can be run without opening a database:

```sh
mm-dlog2pcap path/to/session.dlog /tmp/session.pcap
```
