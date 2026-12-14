# Databases

Hicsum keeps everything (terms, sections, rosters, every attendance mark,
settings, logins and the audit trail) in one database. It works with four
kinds:

| Database | Versions | Extra driver to install | `DATABASE_URL` starts with | Tested by the project |
|---|---|---|---|---|
| **PostgreSQL** (recommended) | 14 or newer (17 is what the project uses) | none | `postgres://` | Full test suite on every change |
| Microsoft SQL Server, Azure SQL Database | SQL Server 2019 or newer | `sqlserver` | `mssql://` | Full test suite on every change (SQL Server 2022), and the Windows install test with SQL Server Express |
| MySQL | 8.0.11 or newer | `mysql` | `mysql://` | Full test suite on every change (MySQL 8.4) |
| MariaDB | 10.6 or newer | `mysql` | `mysql://` | Not tested separately (it uses the MySQL driver) |

SQLite, used when no database is set, is for trials on one computer only.

You tell Hicsum which database to use with one setting, `DATABASE_URL`,
written like a web address:

```text
KIND://LOGIN:PASSWORD@SERVER:PORT/DATABASE-NAME
```

> **Passwords with symbols.** Some characters have a special meaning in the
> address, so write them as codes: `@` as `%40`, `:` as `%3A`, `/` as `%2F`,
> `#` as `%23`, `?` as `%3F`, `%` as `%25`, `&` as `%26`. For example, the
> password `Hi@s#1` becomes `Hi%40s%231`. Or ask for a password with only
> letters and numbers.

## What to ask your database team for

> Please create an **empty database** named `hicsum`, and a **login** that
> owns it (can create and change tables in it). Please allow connections
> from the Hicsum server's address only. It holds **student education
> records** (class attendance), so please encrypt it and its backups, and
> include it in your regular backups. It starts small: roughly one row per
> student per class meeting, so even a large institution stays well under a few
> GB a year.

Keep the database off the public internet: only the Hicsum server should
reach it.

## PostgreSQL

The Linux guides install PostgreSQL for you; you only need this section for
a PostgreSQL server that IT or a cloud provider runs.

```ini
DATABASE_URL=postgres://LOGIN:PASSWORD@db.example.edu:5432/hicsum
```

If the server requires encrypted connections (cloud databases usually do),
add `?sslmode=require` to the end.

## Microsoft SQL Server and Azure SQL

Hicsum uses Microsoft's own Django driver,
[mssql-django](https://pypi.org/project/mssql-django/), with Microsoft's
`mssql-python` connector, which brings its own ODBC driver.

```ini
DATABASE_URL=mssql://LOGIN:PASSWORD@sqlserver.example.edu:1433/hicsum
```

- **Encryption.** Connections are encrypted by default. If your SQL Server
  uses a certificate your servers don't trust yet (common on internal networks), either
  ask the database team to install a trusted certificate, or add
  `?extra_params=TrustServerCertificate%3Dyes` to the end of the address.
- **Azure SQL Database.** The server name looks like
  `yourserver.database.windows.net`, and the login is a SQL login (not your
  Microsoft account). Allow "Azure services" in its networking settings if
  Hicsum runs in Azure.
- **Collation.** The default (`SQL_Latin1_General_CP1_CI_AS`) is fine.
- A **named instance** (`SERVER\INSTANCE`) needs its fixed port instead:
  ask the database team which port it listens on.

Install the driver for your setup:

| Setup | How |
|---|---|
| Linux with Docker | Add `DATABASE_DRIVERS=sqlserver` and the `DATABASE_URL` to `.env`, then `sudo ./hicsum.sh restart` |
| Linux without Docker, Windows | The install script does it when the address starts with `mssql://` |
| Azure, AWS, Google Cloud | Build with `DATABASE_DRIVERS=sqlserver` (each cloud guide shows where) |

## MySQL and MariaDB

```ini
DATABASE_URL=mysql://LOGIN:PASSWORD@mysql.example.edu:3306/hicsum
```

Ask for the database to use the `utf8mb4` character set, so every name is
stored correctly:

```sql
CREATE DATABASE hicsum CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Install the driver the same way as for SQL Server, using `mysql` in place of
`sqlserver`.

## Checking the connection

After you restart Hicsum, open `https://YOUR-ADDRESS/healthz`. It says `ok`
when Hicsum can reach its database, and `database unavailable` when it
can't. If it can't:

- Check the address, login and password (and the symbol codes above).
- Ask the database team whether the Hicsum server's address is allowed
  through their firewall.
- Look at Hicsum's log (each install guide's Troubleshooting part says
  where); the database's error message is there.

## Moving to a different database later

Django's standard `dumpdata` and `loaddata` commands can copy everything
from one database to another. Ask for help on the project's GitHub page
before doing this with real records, and keep the old database until the
new one is checked.
