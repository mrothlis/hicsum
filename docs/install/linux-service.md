# Install Hicsum on a Linux server without Docker

Use this guide if your IT department runs Linux servers but doesn't allow
Docker. Hicsum then runs as an ordinary Linux service: Python and the
gunicorn web server under systemd, with nginx in front for HTTPS. One script
does the install and later updates.

It works on **Ubuntu 22.04 or 24.04 LTS** and **Debian 12 or 13** (it needs
Python 3.10 or newer, which all of them include).

> **Testing status.** The project's automated tests follow this guide on a
> fresh Ubuntu 24.04 machine on every change: the installer with a local
> PostgreSQL database (step 3), the checks in step 3, an administrator and
> fictional data (step 5), the nightly jobs and backup timers (steps 6 and
> 7), a backup and restore (step 7) and removal (step 10). Those tests
> can't cover Let's Encrypt or your own certificate (step 4), a database IT
> runs, updates from one released version to the next (none exist yet), or
> your institution's network, so try it on a test server first.

If Docker is allowed, the [Linux server with Docker](linux-docker.md) guide
is simpler to keep running (its `check` command finds most problems for
you).

## Contents

- [1. Before you start](#1-before-you-start)
- [2. Download Hicsum](#2-download-hicsum)
- [3. Run the installer](#3-run-the-installer)
- [4. Turn on HTTPS](#4-turn-on-https)
- [5. Create your administrator and set it up](#5-create-your-administrator-and-set-it-up)
- [6. The nightly jobs](#6-the-nightly-jobs)
- [7. Backups](#7-backups)
- [7a. Security settings for this server](#7a-security-settings-for-this-server)
- [7b. Absence alert emails (optional)](#7b-absence-alert-emails-optional)
- [8. Updating](#8-updating)
- [9. Troubleshooting](#9-troubleshooting)
- [10. Removing it](#10-removing-it)

## 1. Before you start

Do Parts 0, 1 and 2 of the [Linux server with Docker](linux-docker.md) guide
first. They're the same here: what to ask IT for (leave out the Docker
download addresses), how to connect to the server, how to read the commands,
and preparing the server (updates, time zone, firewall).

Decide on the **database**:

- **local**: the installer puts PostgreSQL on this server. Simplest.
- **existing**: a database your IT department runs: PostgreSQL, Microsoft SQL
  Server or MySQL. Have its address ready, written as described in
  [Databases](databases.md), for example
  `postgres://LOGIN:PASSWORD@db.example.edu:5432/hicsum`.

## 2. Download Hicsum

```sh
sudo apt install -y git
cd /opt
sudo git clone https://github.com/mrothlis/hicsum.git
cd /opt/hicsum
```

**You should see** no errors; `ls` lists `manage.py`, `deploy` and `docs`.
(If it asks for a username and password, see the note in
[Part 3 of the Docker guide](linux-docker.md#part-3-download-hicsum).)

Use `/opt/hicsum`: the service's sandbox can't read folders under `/home`.

## 3. Run the installer

```sh
sudo deploy/linux/hicsum-service.sh install
```

It asks four questions (press Enter to accept a suggestion in `[brackets]`):

1. **Web address**, such as `attendance.example.edu`.
2. **Database**: `local` or `existing` (then paste the address).
3. **HTTPS**: `automatic` gets a free Let's Encrypt certificate now (the
   address must be in public DNS pointing here, with ports 80 and 443 open
   to the internet). `later` skips it; see [step 4](#4-turn-on-https).
4. **Time zone**, such as `America/New_York`.

It then installs Python, nginx and (for `local`) PostgreSQL; creates a
`hicsum` system account; installs Hicsum's Python packages into
`/opt/hicsum/venv`; writes the settings file `/opt/hicsum/.env` with a
random secret key and every optional setting (switched off, each
explained); sets up the database; and starts the `hicsum` service, nginx,
and timers for the nightly jobs and backups. This takes 3 to 10 minutes.

**You should see**, at the end:

```text
Hicsum is running. Open https://attendance.example.edu (or http://attendance.example.edu until HTTPS is on).
Next: create your administrator login with:  sudo hicsum-manage createsuperuser
```

Hicsum now starts by itself whenever the server restarts.

It also printed where the **backup passphrase** is
(`/opt/hicsum/backup-passphrase`). Show it with
`sudo cat /opt/hicsum/backup-passphrase` and save it in your institution's
password manager now: without it, backups can't be restored.

Check it from the server:

```sh
sudo deploy/linux/hicsum-service.sh status
```

**You should see** `active (running)` for `hicsum` and `nginx`, and
`ok  <- Hicsum answers` at the end.

## 4. Turn on HTTPS

Skip this if the installer said `HTTPS is on.`

- **Free Let's Encrypt certificate** (public servers): once DNS and the
  firewall are ready, run:

  ```sh
  sudo certbot --nginx -d attendance.example.edu --redirect
  ```

  It renews itself automatically.
- **A certificate from your IT department**: save the certificate (with its
  intermediate certificates) as `/etc/ssl/certs/hicsum.pem` and the private
  key as `/etc/ssl/private/hicsum.key` (see
  [Part 5.1 of the Docker guide](linux-docker.md#51-only-for-own-certificate-copy-in-your-certificate-files)
  for how to paste or convert them). Then open the web server settings:

  ```sh
  sudo nano /etc/nginx/sites-available/hicsum
  ```

  Below the line `server_name ...;` add these lines:

  ```nginx
      listen 443 ssl;
      ssl_certificate     /etc/ssl/certs/hicsum.pem;
      ssl_certificate_key /etc/ssl/private/hicsum.key;
      if ($scheme = http) { return 301 https://$host$request_uri; }
  ```

  Save (**Ctrl+O**, **Enter**, **Ctrl+X**), then check and reload:

  ```sh
  sudo nginx -t
  sudo systemctl reload nginx
  ```

  **You should see** `syntax is ok` and `test is successful`.

- **An institution load balancer or web server in front that handles HTTPS**:
  point it at this server's port 80. Then tell Hicsum that visitors arrive
  over HTTPS. Open the web server settings:

  ```sh
  sudo nano /etc/nginx/sites-available/hicsum
  ```

  Change the line `proxy_set_header X-Forwarded-Proto $scheme;` to
  `proxy_set_header X-Forwarded-Proto https;`, save, then run
  `sudo nginx -t` and `sudo systemctl reload nginx`. (Ask IT to allow port
  80 on this server only from the load balancer.)

Open `https://YOUR-ADDRESS/healthz`; **you should see** `ok`.

## 5. Create your administrator and set it up

```sh
sudo hicsum-manage createsuperuser
```

Choose a username, an email (optional) and a long password: this login can
see every student's attendance.

Then follow **[Set up Hicsum for your institution](set-up.md)**. On this setup,
wherever it says `python manage.py`, type `sudo hicsum-manage`. To change a
setting:

```sh
sudo nano /opt/hicsum/.env
sudo systemctl restart hicsum
```

Roster files from the registrar go in `/opt/hicsum/data/rosters`: set
`ROSTER_CSV_DIR=/opt/hicsum/data/rosters` in `.env` (the line is already
there, commented out), restart, and try them with
`sudo hicsum-manage sync_rosters`.

To try every feature with fictional people on a **test** server only:
`sudo hicsum-manage load_demo --yes --password CHOOSE-ONE`.

For single sign-on (students need it to check in), once your identity team
has answered your request, the installer's `sso` command asks for their
answers one question at a time, writes the settings and restarts:

```sh
sudo deploy/linux/hicsum-service.sh sso
```

What each answer means is in [Single sign-on](../single-sign-on.md).

## 6. The nightly jobs

The installer turns on `hicsum-nightly.timer`, which runs
`manage.py run_nightly` once a night at `NIGHTLY_AT` (2:30 AM unless you
change it), as the `hicsum` account. Each part does something only when it
applies:

- reads the registrar's roster files, if `ROSTER_CSV_DIR` is set
  ([Rosters](../rosters.md));
- sends the absence alert emails that are due, if they're turned on;
- deletes the "one check-in per phone" records from finished check-ins;
- deletes terms past `RETENTION_DAYS_AFTER_TERM`, if it isn't `0`.

To see when it runs next and what it did last time:

```sh
systemctl list-timers 'hicsum-*'
journalctl -u hicsum-nightly -n 20
```

If you change `NIGHTLY_AT`, run `sudo deploy/linux/hicsum-service.sh update`
to move the timer (it changes nothing else when there's no new version).

## 7. Backups

The installer schedules a backup every night at 1:30 AM (server time). It
saves the database (when it is the local one the installer set up), the
`.env` settings file and the `data` folder in one file in
`/opt/hicsum/backups`, which only root can open, and keeps the newest 14.

Make one now to check it works:

```sh
cd /opt/hicsum
sudo deploy/linux/hicsum-service.sh backup
```

**You should see** `Backup saved: /opt/hicsum/backups/hicsum-DATE.tar.gz.enc`.

**Backups are encrypted** (AES-256) with the passphrase in
`/opt/hicsum/backup-passphrase`, because they hold every student's
attendance. Make sure the passphrase is saved off this server (step 3). If
`backup` warns that a backup is **not** encrypted (for example after you
removed `BACKUP_PASSPHRASE_FILE` from `.env`), make a passphrase file, save
its contents somewhere safe, and tell Hicsum to use it:

```sh
sudo sh -c 'openssl rand -base64 48 > /opt/hicsum/backup-passphrase && chmod 600 /opt/hicsum/backup-passphrase'
sudo cat /opt/hicsum/backup-passphrase
echo 'BACKUP_PASSPHRASE_FILE=/opt/hicsum/backup-passphrase' | sudo tee -a /opt/hicsum/.env
```

**With an existing database** (one IT runs), the backup holds only `.env`
and `data`: your database team's backups cover the attendance records. Ask
them to include the Hicsum database, encrypt its backups, and keep them no
longer than your retention period.

**Keep a copy somewhere else.** Set `BACKUP_OFFSITE_DEST` in `.env` to a
folder where IT has mounted a network share (or an rclone remote), and every
backup is copied there as it is made, keeping the same number as locally.
Or ask IT to copy `/opt/hicsum/backups` off the server with its regular
backups. Either way, the storage must be approved for student records.

**Prove a backup restores.** On installs with the local database, the
installer also schedules a monthly restore test (the 1st at 4:40 AM): it
loads the newest backup into a scratch database, checks what came back and
drops it — the real database is untouched. Run one now:

```sh
sudo deploy/linux/hicsum-service.sh verify-backup
```

**You should see** `OK: the backup restores cleanly (...)`. Run it again
before every update. `status` shows when the last test and offsite copy
happened. **With an existing database** (one IT runs), the test doesn't
apply here: ask your database team to restore one of their backups into a
scratch database now and then, and to tell you it worked.

To restore one (this
replaces the current data, after making a safety backup):

```sh
cd /opt/hicsum
sudo deploy/linux/hicsum-service.sh restore backups/hicsum-DATE.tar.gz.enc
```

Type `yes` when asked. **You should see** `Database restored.` and then
`Hicsum restarted.`

That puts back the database only. To also put back the `data` folder
(roster files) and see the settings that were saved with the backup, add
`--with-files`:

```sh
sudo deploy/linux/hicsum-service.sh restore backups/hicsum-DATE.tar.gz.enc --with-files
```

The files from the backup replace the ones in `data` with the same names.
Your current `.env` is never overwritten: the saved settings go into a new
file, `/opt/hicsum/.env.from-backup`. Compare the two with
`sudo diff /opt/hicsum/.env /opt/hicsum/.env.from-backup`, copy over any
line you need (for example `DJANGO_SECRET_KEY` when moving to a new
server), then run `sudo systemctl restart hicsum`.

Each backup records which Hicsum version made it. If that is not the
version this server runs, the restore says so before it starts. A backup
from an older version is fine: the restore updates it. For a backup from a
newer version, switch the server to that version first (see "Going back to
an earlier version" below, using the newer version's name).

Test a restore once before you go live.

## 7a. Security settings for this server

The installer already:

- runs Hicsum as its own `hicsum` account with no login and no
  administrator rights, under systemd's sandboxing (it can write only to
  `/opt/hicsum/data`, can't see other users' files, and can't gain
  privileges);
- makes `.env` readable only by root and that account;
- installs the exact, checksum-verified package versions in
  `requirements-lock.txt`;
- stops nginx advertising its version. The security headers (Content
  Security Policy and the rest) come from Hicsum itself.

Once HTTPS works (step 4), add HSTS so browsers refuse plain HTTP, then
restart:

```sh
echo 'DJANGO_HSTS_SECONDS=3600' | sudo tee -a /opt/hicsum/.env
sudo systemctl restart hicsum
```

After a week without problems, change `3600` to `31536000` (one year) in
`.env` and restart again.

Ask IT for:

- **Operating system updates:** automatic security updates
  (`sudo apt install unattended-upgrades`), or the server in their normal
  patching.
- **Logs:** Hicsum's log, including the audit trail of who did what, goes
  to the system journal (`journalctl -u hicsum`). Ask IT to forward it with
  their log agent. For a log system that reads JSON, add `LOG_FORMAT=json`
  to `.env` and restart. nginx's own access log
  (`/var/log/nginx/access.log`) records visitors' addresses; Hicsum itself
  never stores them.

## 7b. Absence alert emails (optional)

Skip this unless your institution will use absence alert emails (see
[Security and privacy](../security.md#absence-alert-emails-optional)
for who to ask first). Ask IT for the institution's mail relay's name and port,
permission for this server to send through it, and an approved sender
address. Then add their answers to `/opt/hicsum/.env`:

```sh
sudo nano /opt/hicsum/.env
```

```
ABSENCE_EMAILS=true
EMAIL_HOST=smtp-relay.example.edu
EMAIL_PORT=25
EMAIL_USE_TLS=false
DEFAULT_FROM_EMAIL=Class Attendance <attendance-noreply@example.edu>
```

(With a relay that needs a login, usually port 587, use `EMAIL_USE_TLS=true`
and also add `EMAIL_HOST_USER=...` and `EMAIL_HOST_PASSWORD=...`.) Save with
Ctrl+O, Enter, Ctrl+X, then restart and see which alerts would go out
tonight:

```sh
sudo systemctl restart hicsum
sudo hicsum-manage send_absence_alerts --dry-run
```

Each instructor then turns alerts on for their own section.

## 8. Updating

Pick a time with no classes: the site restarts.

```sh
cd /opt/hicsum
sudo deploy/linux/hicsum-service.sh update
```

It backs up first, downloads the newest **released** version (the newest
version tag, such as `v1.2.0`), shows what changed from the
[changelog](https://github.com/mrothlis/hicsum/blob/main/CHANGELOG.md),
updates the Python packages (to the exact, checked versions in
`requirements-lock.txt`) and the database, restarts, and checks the site
really works (the smoke test). **You should see** `Updated from OLD to NEW.`
and, at the end, `Updated and restarted, and every check passed.` Write
down the OLD version name: you need it to go back. (This install path
updates by hand; the Docker install can also update itself weekly.)

If no version has been released yet, it says so and follows the newest code
on the main branch instead.

To install one particular version, name it:

```sh
sudo deploy/linux/hicsum-service.sh update --to v1.2.0
```

Security fixes arrive as new versions: check the changelog monthly, or watch
the repository on GitHub for releases.

### Going back to an earlier version

If an update causes a problem, put back both the old version and the backup
the update made just before it. The new version may have changed the
database, so going back needs both.

1. Find the backup the update made. It is the newest file from the time of
   the update. Write its name down now, because step 2 makes another one:

   ```sh
   sudo ls -lt /opt/hicsum/backups | head
   ```

2. Go back to the old version (replace `v1.1.0` with the OLD version the
   update showed). It warns that this is an older version: type `yes`.

   ```sh
   cd /opt/hicsum
   sudo deploy/linux/hicsum-service.sh update --to v1.1.0
   ```

3. Restore the backup from step 1:

   ```sh
   sudo deploy/linux/hicsum-service.sh restore backups/hicsum-DATE.tar.gz.enc
   ```

4. Check that Hicsum works, then tell whoever looks after Hicsum what went
   wrong. The next `update` takes you to the newest version again.

## 9. Troubleshooting

| Problem | What to do |
|---|---|
| Anything | First: `sudo deploy/linux/hicsum-service.sh status`. It shows whether the service and nginx run and whether Hicsum answers. |
| See Hicsum's log | `journalctl -u hicsum -n 50` |
| "502 Bad Gateway" | Hicsum isn't running. Check its log (above), fix what it says (often the database address in `.env`), then `sudo systemctl restart hicsum`. |
| "Bad Request (400)" | The address you typed isn't in `DJANGO_ALLOWED_HOSTS` in `.env`. Add it, then restart. |
| "CSRF verification failed" when signing in | HTTPS isn't on yet, or you used `http://`. Finish [step 4](#4-turn-on-https). |
| The check-in QR code opens the wrong address | Set `HICSUM_SITE_URL` in `.env` to the `https://` address students use, then restart. |
| certbot fails | Let's Encrypt must reach this server on ports 80 and 443 at its public address. On a server reachable only internally, use a certificate from IT instead. |
| `nginx: [emerg] ... Address already in use` | Another web server (often Apache) uses port 80: `sudo systemctl disable --now apache2`, then `sudo systemctl restart nginx`. |
| `healthz` says `database unavailable` | See [Checking the connection](databases.md#checking-the-connection). |
| The nightly jobs failed | `journalctl -u hicsum-nightly -n 50`, or run them by hand: `sudo hicsum-manage run_nightly`. |
| Signing in and check-in problems | The same as [the Docker guide's troubleshooting](linux-docker.md#signing-in-and-check-in), using `sudo hicsum-manage` for commands. |
| Asking for help | `sudo deploy/linux/hicsum-service.sh support-bundle` collects logs, versions, service state and health results — with every secret replaced by `[hidden]` — into one file to attach. Open it and look first: logs can still mention people's names. |

## 10. Removing it

Keep a final backup first if your retention schedule requires the records.

```sh
cd /opt/hicsum
sudo deploy/linux/hicsum-service.sh uninstall
```

Type `DELETE` when asked. It removes the service, its timers and the web
server settings, then tells you what's left to delete by hand (the folder
with `.env` and backups, and a local database if you used one).
