# Install on a Linux server with Docker

From an empty Ubuntu Server 24.04 virtual machine to a working site with
HTTPS. Plan on about an hour the first time.

## What you need

- An Ubuntu Server 24.04 virtual machine: 2 CPU cores, 4 GB of memory, 40 GB
  of disk. You'll type commands on it over SSH as a user who can use `sudo`.
- A web address for the site, such as `hicsum.example.edu`, with its DNS
  pointing at the server. Ask whoever runs your campus DNS.
- Ports 80 and 443 open to the server, for HTTPS.
- Your security office's agreement that this server may hold student records.

## 1. Install Docker

```bash
sudo apt update && sudo apt install -y docker.io docker-compose-v2 git
sudo systemctl enable --now docker
```

## 2. Get the code

```bash
sudo git clone https://github.com/OWNER/REPOSITORY.git /opt/attendance
cd /opt/attendance
```

(Replace `OWNER/REPOSITORY` with this project's address.)

## 3. Write the settings file

```bash
sudo cp .env.example .env
sudo chmod 600 .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # run three times
sudo nano .env
```

Set at least:

| Setting | Value |
|---|---|
| `DJANGO_SECRET_KEY` | the first random value |
| `POSTGRES_PASSWORD` | the second random value |
| `DJANGO_SUPERUSER_PASSWORD` | the third random value (your first administrator's password) |
| `DJANGO_ALLOWED_HOSTS`, `SITE_ADDRESS` | your web address, such as `hicsum.example.edu` |
| `DJANGO_CSRF_TRUSTED_ORIGINS`, `HICSUM_SITE_URL` | the same address with `https://` in front |
| `TIME_ZONE` | your time zone, such as `America/New_York` |

For HTTPS: `HTTPS_MODE=automatic` gets a free Let's Encrypt certificate (the
server must be reachable from the internet). With a certificate from your
institution, set `HTTPS_MODE=own-certificate` and put `certificate.pem` and
`private-key.pem` in `data/certs/`.

## 4. Start it

```bash
sudo docker compose up -d --build
sudo docker compose ps          # app, db, jobs and caddy should be "running"
curl -fsS http://127.0.0.1:8000/healthz   # prints ok
```

Open `https://your-address/` and sign in as `admin` with the password from
step 3. *Admin* (top right) is where you add terms and sections by hand.

## 5. Rosters, sign-in and the nightly job

- **Rosters:** instructors can upload their own, or put the registrar's
  nightly files in `data/rosters/` and set `ROSTER_CSV_DIR=/data/rosters`
  ([Rosters](../rosters.md)).
- **Campus sign-in:** students need it to check in. [Single sign-on](../single-sign-on.md)
  walks through choosing SAML or OpenID Connect, what to send your IT office,
  and the settings to add here.
- **Retention:** set `RETENTION_DAYS_AFTER_TERM` once your registrar gives you
  the period.

After changing `.env`: `sudo docker compose up -d`.

## 6. Backups

The database lives in a Docker volume. A nightly copy:

```bash
sudo docker compose exec -T db pg_dump -U attendance attendance | gzip > /var/backups/attendance-$(date +%F).sql.gz
```

Put that line in root's crontab, copy the files somewhere encrypted off the
server, and keep them no longer than your retention period. Test a restore
before the pilot. A helper command for backups and updates, like
Syllabrary's, is planned.

## 7. Updates

```bash
cd /opt/attendance && sudo git pull && sudo docker compose up -d --build
```

## Try it first with fictional data

```bash
sudo docker compose exec app python manage.py load_demo --yes --password choose-one
```

Only on a trial copy: it adds fictional people.
