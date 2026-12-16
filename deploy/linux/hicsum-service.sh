#!/usr/bin/env bash
# Install, update or remove Hicsum as a Linux service, WITHOUT Docker:
# Python virtual environment + gunicorn under systemd + nginx in front.
# For Ubuntu 22.04/24.04 and Debian 12/13 (Python 3.10 or newer). Full instructions:
# docs/install/linux-service.md
#
#   sudo deploy/linux/hicsum-service.sh install
#   sudo deploy/linux/hicsum-service.sh update [--to vX.Y.Z]
#   sudo deploy/linux/hicsum-service.sh status
#   sudo deploy/linux/hicsum-service.sh backup
#   sudo deploy/linux/hicsum-service.sh restore backups/FILE [--with-files]
#   sudo deploy/linux/hicsum-service.sh verify-backup [FILE]
#   sudo deploy/linux/hicsum-service.sh sso
#   sudo deploy/linux/hicsum-service.sh support-bundle
#   sudo deploy/linux/hicsum-service.sh uninstall
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
VENV="$APP_DIR/venv"
ENV_FILE="$APP_DIR/.env"
SVC_USER="hicsum"
UNIT="/etc/systemd/system/hicsum.service"
NIGHTLY_UNIT="/etc/systemd/system/hicsum-nightly.service"
NIGHTLY_TIMER="/etc/systemd/system/hicsum-nightly.timer"
BACKUP_UNIT="/etc/systemd/system/hicsum-backup.service"
BACKUP_TIMER="/etc/systemd/system/hicsum-backup.timer"
VERIFY_UNIT="/etc/systemd/system/hicsum-verify.service"
VERIFY_TIMER="/etc/systemd/system/hicsum-verify.timer"
HEALTH_UNIT="/etc/systemd/system/hicsum-health.service"
HEALTH_TIMER="/etc/systemd/system/hicsum-health.timer"
BACKUP_DIR="$APP_DIR/backups"
NGINX_SITE="/etc/nginx/sites-available/hicsum"
MANAGE_BIN="/usr/local/bin/hicsum-manage"

say() { printf '%s\n' "$*"; }
die() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
ask() {  # ask PROMPT DEFAULT -> REPLY
  if [ -n "${2:-}" ]; then printf '%s [%s]: ' "$1" "$2"; else printf '%s: ' "$1"; fi
  read -r REPLY || REPLY=""
  [ -n "$REPLY" ] || REPLY="${2:-}"
}
env_get() { [ -f "$ENV_FILE" ] && sed -n "s/^$1=//p" "$ENV_FILE" | tail -n 1 || true; }
env_set() {  # env_set NAME VALUE: change that line in .env, or add it at the end
  local tmp
  tmp="$(mktemp)"
  { grep -v "^$1=" "$ENV_FILE" || true; printf '%s=%s\n' "$1" "$2"; } > "$tmp"
  cat "$tmp" > "$ENV_FILE"; rm -f "$tmp"
  chown "root:$SVC_USER" "$ENV_FILE"; chmod 640 "$ENV_FILE"
}

# mark_safety NAME ok|failed NOTE: remember when an offsite copy or restore
# test last happened (shown by "status" and in the support bundle).
mark_safety() {
  mkdir -p "$BACKUP_DIR"
  printf '%s %s %s\n' "$(date +%Y-%m-%d)" "$2" "$3" > "$BACKUP_DIR/.$1-status"
}

# offsite_copy FILE KEEP: copy a finished backup to BACKUP_OFFSITE_DEST. A
# failure is reported and remembered, but never breaks the backup itself.
offsite_copy() {
  local file="$1" keep="$2" dest problem=""
  dest="$(env_get BACKUP_OFFSITE_DEST)"
  [ -n "$dest" ] || return 0
  if [ -d "$dest" ]; then
    if ! cp "$file" "$dest/" 2>/dev/null; then
      problem="Couldn't write the backup to $dest. Is it full, or read-only?"
    else
      ls -1t "$dest"/hicsum-*.tar.gz* 2>/dev/null | tail -n +"$((keep + 1))" | while read -r old; do rm -f "$old"; done
    fi
  else
    case "$dest" in
      *:*)
        if ! command -v rclone >/dev/null 2>&1; then
          problem="BACKUP_OFFSITE_DEST looks like an rclone remote ($dest), but rclone isn't installed (sudo apt install rclone)."
        elif ! rclone copyto "$file" "$dest/$(basename "$file")" >/dev/null 2>&1; then
          problem="rclone couldn't copy the backup to $dest. Check: rclone lsd ${dest%%:*}:"
        fi
        ;;
      *) problem="BACKUP_OFFSITE_DEST ($dest) isn't a folder. Is the share mounted?" ;;
    esac
  fi
  if [ -n "$problem" ]; then
    say "WARNING: the backup was saved on this server, but the offsite copy failed:"
    say "  $problem"
    mark_safety offsite failed "$problem"
    manage record_backup --offsite --failed --note "$problem" >/dev/null 2>&1 || true
    return 0
  fi
  say "Offsite copy saved: $dest/$(basename "$file")"
  mark_safety offsite ok "to $dest"
  manage record_backup --offsite --note "to $dest" >/dev/null 2>&1 || true
}
random_string() {
  local s=""
  while [ "${#s}" -lt "$1" ]; do s="$s$(head -c 512 /dev/urandom | LC_ALL=C tr -dc 'A-Za-z0-9')"; done
  printf '%s' "${s:0:$1}"
}
manage() { (cd "$APP_DIR" && sudo -u "$SVC_USER" "$VENV/bin/python" manage.py "$@"); }

need_root() { [ "$(id -u)" -eq 0 ] || die "Type sudo in front: sudo $0 ${CMD:-}"; }

install_packages() {
  local db="$1"
  say "Installing system packages (a few minutes)..."
  apt-get update
  apt-get install -y python3 python3-venv python3-dev nginx certbot python3-certbot-nginx git curl
  case "$db" in
    local) apt-get install -y postgresql ;;
    sqlserver) apt-get install -y unixodbc ;;
    mysql) apt-get install -y default-libmysqlclient-dev build-essential pkg-config ;;
  esac
  python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' \
    || die "Python 3.10 or newer is needed; this system has $(python3 --version). Use Ubuntu 22.04 LTS or Debian 12 or newer."
}

install_python() {
  local url; url="$(env_get DATABASE_URL)"
  say "Installing Hicsum's Python packages..."
  [ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
  "$VENV/bin/pip" install --upgrade pip >/dev/null
  # Exact versions with checksums: the same packages CI tests and Docker uses.
  "$VENV/bin/pip" install --require-hashes -r "$APP_DIR/requirements-lock.txt"
  case "$url" in
    mssql*) "$VENV/bin/pip" install -r "$APP_DIR/requirements-sqlserver.txt" ;;
    mysql*) "$VENV/bin/pip" install -r "$APP_DIR/requirements-mysql.txt" ;;
  esac
}

prepare_app() {
  mkdir -p "$APP_DIR/data/rosters" "$APP_DIR/staticfiles"
  chown -R "$SVC_USER:$SVC_USER" "$APP_DIR/data" "$APP_DIR/staticfiles"
  chown "root:$SVC_USER" "$ENV_FILE"; chmod 640 "$ENV_FILE"
  say "Setting up the database..."
  manage migrate --noinput
  manage collectstatic --noinput >/dev/null
  manage setup_site
}

write_units() {
  cat > "$UNIT" <<EOF
[Unit]
Description=Hicsum class attendance
After=network-online.target postgresql.service
Wants=network-online.target

[Service]
User=$SVC_USER
Group=$SVC_USER
WorkingDirectory=$APP_DIR
ExecStart=$VENV/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3 --no-control-socket --access-logfile -
Restart=always
RestartSec=5
UMask=0027
# Hardening: the service can write only its data folder, sees no other
# users' files or devices, and can't gain privileges or load kernel modules.
NoNewPrivileges=true
PrivateTmp=true
PrivateDevices=true
ProtectSystem=strict
ReadWritePaths=$APP_DIR/data
ProtectHome=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectKernelLogs=true
ProtectControlGroups=true
ProtectClock=true
ProtectHostname=true
RestrictSUIDSGID=true
RestrictRealtime=true
RestrictNamespaces=true
LockPersonality=true
CapabilityBoundingSet=
AmbientCapabilities=
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6 AF_NETLINK
SystemCallArchitectures=native

[Install]
WantedBy=multi-user.target
EOF
  # The nightly attendance jobs: roster files (if ROSTER_CSV_DIR is set),
  # absence alert emails (if turned on), clearing check-in device records and
  # the retention purge. At NIGHTLY_AT (24-hour HH:MM, server time).
  local at; at="$(env_get NIGHTLY_AT)"
  case "$at" in [0-2][0-9]:[0-5][0-9]) ;; *) at="02:30" ;; esac
  cat > "$NIGHTLY_UNIT" <<EOF
[Unit]
Description=Hicsum: nightly attendance jobs

[Service]
Type=oneshot
User=$SVC_USER
WorkingDirectory=$APP_DIR
ExecStart=$VENV/bin/python manage.py run_nightly
EOF
  cat > "$NIGHTLY_TIMER" <<EOF
[Unit]
Description=Hicsum: nightly attendance jobs at $at

[Timer]
OnCalendar=*-*-* $at:00
Persistent=true

[Install]
WantedBy=timers.target
EOF
  cat > "$BACKUP_UNIT" <<EOF
[Unit]
Description=Hicsum: nightly backup

[Service]
Type=oneshot
ExecStart=$APP_DIR/deploy/linux/hicsum-service.sh backup
EOF
  cat > "$BACKUP_TIMER" <<'EOF'
[Unit]
Description=Hicsum: nightly backup

[Timer]
OnCalendar=*-*-* 01:30:00
Persistent=true

[Install]
WantedBy=timers.target
EOF
  cat > "$VERIFY_UNIT" <<EOF
[Unit]
Description=Hicsum: monthly restore test (scratch database; the real one is untouched)

[Service]
Type=oneshot
ExecStart=$APP_DIR/deploy/linux/hicsum-service.sh verify-backup
EOF
  cat > "$VERIFY_TIMER" <<'EOF'
[Unit]
Description=Hicsum: monthly restore test

[Timer]
OnCalendar=*-*-01 04:40:00
Persistent=true

[Install]
WantedBy=timers.target
EOF
  cat > "$HEALTH_UNIT" <<EOF
[Unit]
Description=Hicsum: hourly health check (emails administrators about problems)

[Service]
Type=oneshot
User=$SVC_USER
WorkingDirectory=$APP_DIR
ExecStart=$VENV/bin/python manage.py check_health
EOF
  cat > "$HEALTH_TIMER" <<'EOF'
[Unit]
Description=Hicsum: hourly health check

[Timer]
OnCalendar=*-*-* *:15:00
Persistent=true

[Install]
WantedBy=timers.target
EOF
  cat > "$MANAGE_BIN" <<EOF
#!/bin/sh
# Run a Hicsum management command, e.g.: sudo hicsum-manage createsuperuser
cd "$APP_DIR" && exec sudo -u $SVC_USER "$VENV/bin/python" manage.py "\$@"
EOF
  chmod 755 "$MANAGE_BIN"
  systemctl daemon-reload
}

write_nginx() {
  local host="$1" v6="    listen [::]:80;"
  [ -s /proc/net/if_inet6 ] || v6="    # (no IPv6 on this server)"
  cat > "$NGINX_SITE" <<EOF
# Hicsum, written by hicsum-service.sh. certbot adds the HTTPS lines.
server {
    listen 80;
$v6
    server_name $host;
    client_max_body_size 6m;
    # Don't advertise the nginx version. Hicsum itself sends the security
    # headers (Content-Security-Policy, HSTS once DJANGO_HSTS_SECONDS is set, ...).
    server_tokens off;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 120s;
    }
}
EOF
  ln -sf "$NGINX_SITE" /etc/nginx/sites-enabled/hicsum
  rm -f /etc/nginx/sites-enabled/default
  nginx -t
  systemctl enable --now nginx >/dev/null
  systemctl reload nginx
}

cmd_install() {
  need_root
  [ -f "$APP_DIR/manage.py" ] || die "Run this from inside the Hicsum folder you downloaded."
  local host="" tz="" db="" url="" https=""
  say "Hicsum setup (without Docker). Press Enter to accept the suggestion in [brackets]."
  say ""
  say "1. Web address people will use, without https:// (for example attendance.example.edu)."
  ask "   Web address" "$(env_get DJANGO_ALLOWED_HOSTS | cut -d, -f1)"; host="${REPLY#https://}"; host="${host%%/*}"
  [ -n "$host" ] || die "A web address is needed."
  say ""
  say "2. Database:"
  say "   local      Install PostgreSQL on this server (simplest)"
  say "   existing   Use a database your IT department runs (PostgreSQL, SQL Server or MySQL)"
  ask "   Database" "$([ -n "$(env_get DATABASE_URL)" ] && echo existing || echo local)"; db="$REPLY"
  case "$db" in local|existing) ;; *) die "Type local or existing." ;; esac
  if [ "$db" = existing ]; then
    url="$(env_get DATABASE_URL)"
    if [ -z "$url" ]; then
      say "   Paste the database address (see docs/install/databases.md), for example"
      say "   postgres://LOGIN:PASSWORD@db.example.edu:5432/hicsum"
      ask "   Database address" ""; url="$REPLY"
    fi
    [ -n "$url" ] || die "A database address is needed."
  fi
  say ""
  say "3. HTTPS:"
  say "   automatic  Free Let's Encrypt certificate (the address must be public, ports 80 and 443 open)"
  say "   later      Set it up later or with your own certificate (see the guide)"
  ask "   HTTPS" "automatic"; https="$REPLY"
  say ""
  ask "4. Local time zone" "$(env_get TIME_ZONE | grep . || echo America/New_York)"; tz="$REPLY"
  [ ! -d /usr/share/zoneinfo ] || [ -f "/usr/share/zoneinfo/$tz" ] || die "\"$tz\" isn't a time zone name."

  local kind="local"
  case "$url" in mssql*) kind=sqlserver ;; mysql*) kind=mysql ;; postgres*) kind=postgres ;; esac
  install_packages "$kind"
  id "$SVC_USER" >/dev/null 2>&1 || useradd --system --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$SVC_USER"

  if [ "$db" = local ]; then
    local pw; pw="$(env_get POSTGRES_PASSWORD)"; [ -n "$pw" ] || pw="$(random_string 32)"
    systemctl enable --now postgresql >/dev/null
    if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='hicsum'" | grep -q 1; then
      sudo -u postgres psql -q -c "CREATE ROLE hicsum LOGIN PASSWORD '$pw'"
    fi
    sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='hicsum'" | grep -q 1 \
      || sudo -u postgres createdb -O hicsum hicsum
    url="postgres://hicsum:$pw@127.0.0.1:5432/hicsum"
    POSTGRES_PASSWORD_LINE="POSTGRES_PASSWORD=$pw"
  else
    POSTGRES_PASSWORD_LINE=""
  fi

  local secret; secret="$(env_get DJANGO_SECRET_KEY)"
  case "$secret" in ""|change-me*) secret="$(random_string 64)" ;; esac
  # New installs encrypt their backups (they hold .env and student records).
  local backup_lines="" passfile="$APP_DIR/backup-passphrase"
  if [ ! -f "$ENV_FILE" ]; then
    [ -f "$passfile" ] || (umask 077; random_string 48 > "$passfile")
    chown root:root "$passfile"; chmod 600 "$passfile"
    backup_lines="# Backups are encrypted with the passphrase in this file. Keep a copy of it somewhere safe.
BACKUP_PASSPHRASE_FILE=$passfile"
  fi
  [ ! -f "$ENV_FILE" ] || cp "$ENV_FILE" "$ENV_FILE.backup-$(date +%Y%m%d-%H%M%S)"
  local keep=""
  [ -f "$ENV_FILE" ] && keep="$(grep -Ev '^(#|$|DJANGO_SECRET_KEY=|DJANGO_DEBUG=|DJANGO_ALLOWED_HOSTS=|DJANGO_CSRF_TRUSTED_ORIGINS=|DJANGO_BEHIND_HTTPS_PROXY=|DJANGO_SSL_REDIRECT=|DATABASE_URL=|POSTGRES_PASSWORD=|TIME_ZONE=|HICSUM_SITE_URL=)' "$ENV_FILE" || true)"
  # A new install starts with every optional setting from .env.example (from
  # "Look and feel" on), with its explanations.
  [ -n "$keep" ] || keep="$(sed -n '/^# --- Look and feel/,$p' "$APP_DIR/.env.example" | sed "s|/data/rosters|$APP_DIR/data/rosters|")"
  umask 027
  cat > "$ENV_FILE" <<EOF
# Hicsum settings, written by hicsum-service.sh on $(date +%Y-%m-%d).
# Every setting is explained in docs/admin-reference.md. After a change:
#   sudo systemctl restart hicsum
DJANGO_ALLOWED_HOSTS=$host,localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=https://$host
HICSUM_SITE_URL=https://$host
DJANGO_BEHIND_HTTPS_PROXY=true
DJANGO_SECRET_KEY=$secret
DJANGO_DEBUG=false
DATABASE_URL=$url
$POSTGRES_PASSWORD_LINE
TIME_ZONE=$tz
$backup_lines

$keep
EOF
  umask 022
  if [ -n "$backup_lines" ]; then
    say ""
    say "Backups will be encrypted. The passphrase is in $passfile."
    say "IMPORTANT: copy it to a safe place now (a password manager or your IT department's"
    say "secrets vault). Without it, nobody can restore a backup. Show it with: sudo cat $passfile"
  fi

  install_python
  prepare_app
  write_units
  systemctl enable --now hicsum >/dev/null
  systemctl restart hicsum
  systemctl enable --now hicsum-backup.timer >/dev/null
  systemctl enable --now hicsum-health.timer >/dev/null
  systemctl enable --now hicsum-nightly.timer >/dev/null
  # The monthly restore test only works when the database is the local one
  # this script set up; with an outside database, its own tools back it up.
  [ -z "$POSTGRES_PASSWORD_LINE" ] || systemctl enable --now hicsum-verify.timer >/dev/null
  write_nginx "$host"

  if [ "$https" = automatic ]; then
    say "Getting a certificate from Let's Encrypt..."
    if certbot --nginx -d "$host" --non-interactive --agree-tos --register-unsafely-without-email --redirect; then
      say "HTTPS is on."
    else
      say "Couldn't get a certificate yet (see the Troubleshooting part of the guide)."
      say "The site works on http:// meanwhile. Try again later with: sudo certbot --nginx -d $host --redirect"
    fi
  fi

  sleep 2
  if curl -fsS -o /dev/null -H "Host: localhost" -H "X-Forwarded-Proto: https" http://127.0.0.1:8000/healthz; then
    say ""
    say "Hicsum is running. Open https://$host (or http://$host until HTTPS is on)."
    say "Next: create your administrator login with:  sudo hicsum-manage createsuperuser"
  else
    journalctl -u hicsum -n 30 --no-pager || true
    die "Hicsum didn't answer. The log is above; see Troubleshooting in docs/install/linux-service.md."
  fi
}

# Backups: the database (when it is the local PostgreSQL this script set up),
# .env and the data folder, in one file under backups/ that only root can
# read. With BACKUP_PASSPHRASE_FILE in .env, the file is encrypted (AES-256).
cmd_backup() {
  need_root
  [ -f "$ENV_FILE" ] || die "Hicsum isn't installed here yet."
  local keep pass work stamp file
  keep="$(env_get BACKUP_KEEP)"; case "$keep" in ''|*[!0-9]*) keep=14 ;; esac
  pass="$(env_get BACKUP_PASSPHRASE_FILE)"
  mkdir -p "$BACKUP_DIR"; chmod 700 "$BACKUP_DIR"
  stamp="$(date +%Y-%m-%d-%H%M%S)"; work="$(mktemp -d)"; file="$BACKUP_DIR/hicsum-$stamp.tar.gz"
  umask 077
  if [ -n "$(env_get POSTGRES_PASSWORD)" ]; then
    (cd / && sudo -u postgres pg_dump --clean --if-exists --no-owner hicsum) > "$work/database.sql" \
      || { rm -rf "$work"; die "The database backup failed."; }
  else
    printf 'The database is run elsewhere; back it up with its own tools.\n' > "$work/DATABASE-NOT-INCLUDED.txt"
  fi
  cp "$ENV_FILE" "$work/settings.env"
  tar -C "$APP_DIR" -cf "$work/data.tar" data 2>/dev/null || true
  version_info > "$work/VERSION.txt"
  {
    printf 'Hicsum backup made %s on %s\n' "$(date)" "$(hostname)"
    cat "$work/VERSION.txt"
    printf 'Restore with: sudo %s restore %s (add --with-files for the data folder and settings)\n' "$0" "$(basename "$file")"
  } > "$work/README.txt"
  tar -C "$work" -czf "$file" .
  rm -rf "$work"
  if [ -z "$pass" ]; then
    say "WARNING: this backup is NOT encrypted. It holds .env (secret key, database password),"
    say "and every student's attendance record. To encrypt backups, see docs/security.md (Backups)."
  fi
  if [ -n "$pass" ]; then
    [ -r "$pass" ] || { rm -f "$file"; die "Can't read BACKUP_PASSPHRASE_FILE ($pass)."; }
    openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -md sha256 -salt -pass "file:$pass" -in "$file" -out "$file.enc" \
      || { rm -f "$file" "$file.enc"; die "Encrypting the backup failed."; }
    rm -f "$file"; file="$file.enc"
  fi
  umask 022
  ls -1t "$BACKUP_DIR"/hicsum-*.tar.gz* 2>/dev/null | tail -n +"$((keep + 1))" | while read -r old; do rm -f "$old"; done
  say "Backup saved: $file"
  manage record_backup --note "$(basename "$file")" >/dev/null 2>&1 || true
  offsite_copy "$file" "$keep"
}

# Restore test: load the newest backup (or FILE) into a scratch database on
# the local PostgreSQL, count what came back, and drop it. The real database
# is not touched. Only for installs whose database this script set up.
cmd_verify_backup() {
  need_root
  [ -f "$ENV_FILE" ] || die "Hicsum isn't installed here yet."
  [ -n "$(env_get POSTGRES_PASSWORD)" ] || die "Your database is run elsewhere, so its backups are made and tested with its own tools. Ask its administrator to restore one into a scratch database now and then, and to tell you it worked."
  local file="${1:-}" pass work problem="" tables=0 migrations=0 detail=""
  if [ -z "$file" ]; then
    file="$(ls -1t "$BACKUP_DIR"/hicsum-*.tar.gz* 2>/dev/null | head -n 1 || true)"
    [ -n "$file" ] || die "There are no backups in $BACKUP_DIR yet. Make one first: sudo $0 backup"
  fi
  [ -f "$file" ] || [ ! -f "$BACKUP_DIR/$file" ] || file="$BACKUP_DIR/$file"
  [ -f "$file" ] || die "Can't find $file"
  say "Restore test: putting $(basename "$file") into a scratch database. The real database is not touched."
  pass="$(env_get BACKUP_PASSPHRASE_FILE)"; work="$(mktemp -d)"
  if [ "${file%.enc}" != "$file" ]; then
    if [ -z "$pass" ] || [ ! -r "$pass" ]; then
      problem="the backup is encrypted but BACKUP_PASSPHRASE_FILE can't be read"
    elif ! openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -md sha256 -pass "file:$pass" -in "$file" -out "$work/b.tar.gz" 2>/dev/null; then
      problem="the backup couldn't be decrypted: wrong passphrase?"
    else
      tar -C "$work" -xzf "$work/b.tar.gz" 2>/dev/null || problem="the backup file couldn't be read"
    fi
  else
    tar -C "$work" -xzf "$file" 2>/dev/null || problem="the backup file couldn't be read"
  fi
  [ -n "$problem" ] || [ -s "$work/database.sql" ] || problem="the backup has no database in it"
  if [ -z "$problem" ]; then
    chmod 755 "$work"; chmod 644 "$work/database.sql"
    (cd / && sudo -u postgres dropdb --if-exists hicsum_verify) >/dev/null 2>&1 || true
    if ! (cd / && sudo -u postgres createdb hicsum_verify) >/dev/null 2>&1; then
      problem="the scratch database couldn't be created"
    elif ! (cd / && sudo -u postgres psql -d hicsum_verify -v ON_ERROR_STOP=1 -q -f "$work/database.sql") >/dev/null 2>"$work/load-errors"; then
      problem="loading the backup into the scratch database failed: $(tail -n 1 "$work/load-errors" 2>/dev/null | cut -c1-200)"
    else
      tables="$( (cd / && sudo -u postgres psql -d hicsum_verify -tAc "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'") 2>/dev/null | tr -d '[:space:]')"
      migrations="$( (cd / && sudo -u postgres psql -d hicsum_verify -tAc "SELECT count(*) FROM django_migrations") 2>/dev/null | tr -d '[:space:]')"
      if [ "${tables:-0}" -lt 15 ] 2>/dev/null || [ "${migrations:-0}" -lt 1 ] 2>/dev/null; then
        problem="the restored database looks wrong (${tables:-0} tables, ${migrations:-0} database updates applied)"
      else
        detail="$(basename "$file"): $tables tables restored"
      fi
    fi
    (cd / && sudo -u postgres dropdb --if-exists hicsum_verify) >/dev/null 2>&1 || true
  fi
  rm -rf "$work"
  if [ -n "$problem" ]; then
    say "FAILED: $problem"
    say "Until this is fixed, assume the backups cannot be restored. See docs/security.md (Backups)."
    mark_safety verify failed "$problem"
    manage record_backup --verified --failed --note "$problem" >/dev/null 2>&1 || true
    return 1
  fi
  say "OK: the backup restores cleanly ($detail)."
  mark_safety verify ok "$detail"
  manage record_backup --verified --note "$detail" >/dev/null 2>&1 || true
}

# What this copy of Hicsum is: the release (or commit) and its newest database migration.
version_info() {
  local version migration
  version="$(git -C "$APP_DIR" describe --tags --always --dirty 2>/dev/null || echo unknown)"
  migration="$(find "$APP_DIR/hicsum/migrations" -maxdepth 1 -name '0*.py' 2>/dev/null | sort | tail -n 1)"
  migration="$(basename "${migration:-unknown}" .py)"
  printf 'version=%s\nmigration=%s\n' "$version" "$migration"
}

# compare_versions FILE: warn when a backup was made by a different version than this one.
compare_versions() {
  local saved="$1" theirs ours their_mig our_mig
  if [ ! -f "$saved" ]; then
    say "Note: this backup doesn't say which Hicsum version made it (it is older than this check)."
    return 0
  fi
  theirs="$(sed -n 's/^version=//p' "$saved")"; their_mig="$(sed -n 's/^migration=//p' "$saved")"
  ours="$(version_info | sed -n 's/^version=//p')"; our_mig="$(version_info | sed -n 's/^migration=//p')"
  [ "$their_mig" != "$our_mig" ] || [ "$theirs" != "$ours" ] || return 0
  say ""
  say "WARNING: this backup was made by Hicsum $theirs (database $their_mig)."
  say "         This server now runs $ours (database $our_mig)."
  if [ "$their_mig" \> "$our_mig" ]; then
    say "         The backup is from a NEWER version. Switch this server to that version first:"
    say "           sudo $0 update --to ${theirs%%-*}"
    say "         then run this restore again. See \"Going back to an earlier version\" in docs/install/linux-service.md."
  else
    say "         The backup is from an older version. That is fine: the restore brings the"
    say "         database up to this version afterwards."
  fi
  say ""
}

cmd_restore() {
  need_root
  local file="" with_files=no arg pass work
  for arg in "$@"; do
    case "$arg" in
      --with-files) with_files=yes ;;
      -*) die "Unknown option: $arg" ;;
      *) file="$arg" ;;
    esac
  done
  [ -n "$file" ] || { ls -1t "$BACKUP_DIR"/hicsum-*.tar.gz* 2>/dev/null || true; die "Say which one: sudo $0 restore backups/hicsum-DATE.tar.gz"; }
  [ -f "$file" ] || [ ! -f "$BACKUP_DIR/$file" ] || file="$BACKUP_DIR/$file"
  [ -f "$file" ] || die "Can't find $file"
  pass="$(env_get BACKUP_PASSPHRASE_FILE)"; work="$(mktemp -d)"
  if [ "${file%.enc}" != "$file" ]; then
    [ -n "$pass" ] && [ -r "$pass" ] || { rm -rf "$work"; die "This backup is encrypted. Set BACKUP_PASSPHRASE_FILE in .env to the file with its passphrase."; }
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -md sha256 -pass "file:$pass" -in "$file" -out "$work/b.tar.gz" \
      || { rm -rf "$work"; die "Couldn't decrypt the backup: wrong passphrase?"; }
    tar -C "$work" -xzf "$work/b.tar.gz"
  else
    tar -C "$work" -xzf "$file" || { rm -rf "$work"; die "That file isn't a Hicsum backup."; }
  fi
  [ -s "$work/database.sql" ] || { rm -rf "$work"; die "This backup has no database in it (the database is run elsewhere: restore it with its own tools)."; }
  compare_versions "$work/VERSION.txt"
  [ "$with_files" = no ] || say "This also puts back the files in the data folder from the backup."
  ask "This REPLACES everything in Hicsum's database with the backup. Type yes to continue" ""
  [ "$REPLY" = yes ] || { rm -rf "$work"; die "Nothing was changed."; }
  say "Making a safety backup of the current data first..."; cmd_backup
  systemctl stop hicsum
  chmod 755 "$work"; chmod 644 "$work/database.sql"
  # The backup has no owners in it (pg_dump --no-owner), so restore AS the app's own
  # database login: the tables it creates then belong to that login, which can use them.
  # Restored as the postgres superuser, they would belong to postgres ("permission denied").
  (cd / && sudo -u postgres psql -d hicsum -v ON_ERROR_STOP=1 -q -c 'SET ROLE hicsum' -f "$work/database.sql") >/dev/null \
    || { rm -rf "$work"; systemctl start hicsum; die "Restoring failed. Your safety backup is the newest file in $BACKUP_DIR."; }
  say "Database restored."
  if [ "$with_files" = yes ]; then
    if [ -f "$work/data.tar" ]; then
      if tar -C "$APP_DIR" -xf "$work/data.tar"; then
        chown -R "$SVC_USER:$SVC_USER" "$APP_DIR/data"
        say "Data folder restored (files in the backup replaced the ones with the same name)."
      else
        say "WARNING: putting back the data folder failed. The database is restored."
      fi
    fi
    if [ -f "$work/settings.env" ]; then
      install -m 600 "$work/settings.env" "$APP_DIR/.env.from-backup"
      say "The settings saved in the backup are in $APP_DIR/.env.from-backup. Your .env was NOT changed."
      say "Compare them with:  sudo diff $APP_DIR/.env $APP_DIR/.env.from-backup"
      say "Copy over any line you need, then run: sudo systemctl restart hicsum"
    fi
  fi
  rm -rf "$work"
  manage migrate --noinput  # a backup from an older version: bring its database up to this version
  systemctl start hicsum
  say "Hicsum restarted."
}

# The newest release tag (v1.2.3), or nothing when there are no releases yet.
newest_release() { git -C "$APP_DIR" tag -l 'v*' --sort=-v:refname | head -n 1; }

cmd_update() {
  need_root
  [ -f "$ENV_FILE" ] || die "Hicsum isn't installed here yet. Run: sudo $0 install"
  local to="" target before after
  while [ $# -gt 0 ]; do
    case "$1" in
      --to) to="${2:-}"; [ -n "$to" ] || die "Say which version: --to v1.2.3"; shift 2 ;;
      --to=*) to="${1#--to=}"; shift ;;
      *) die "Unknown option: $1 (try: sudo $0 update --to v1.2.3)" ;;
    esac
  done
  cd "$APP_DIR"
  if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    git status --short --untracked-files=no
    die "Files that came with Hicsum were changed on this server (listed above). Undo them with: cd $APP_DIR && sudo git checkout -- . and run update again."
  fi
  say "Checking for new versions..."
  git fetch --tags --quiet origin || die "Download failed. Check this server's internet access and try again."
  if [ -n "$to" ]; then
    git rev-parse -q --verify "refs/tags/$to" >/dev/null || { say "Released versions:"; git tag -l 'v*' --sort=-v:refname | head -n 10; die "There is no version called $to."; }
    target="$to"
  else
    target="$(newest_release)"
    if [ -z "$target" ]; then
      say "Note: no released versions yet, so this follows the newest code on the main branch,"
      say "which may include changes still being tested."
      target="origin/main"
    fi
  fi
  before="$(git describe --tags --always 2>/dev/null)"
  if [ "$(git rev-parse HEAD)" = "$(git rev-parse "$target^{commit}")" ]; then
    say "You already have $target ($before). Nothing to download."
    return 0
  fi
  if git merge-base --is-ancestor "$target" HEAD 2>/dev/null; then
    say "WARNING: $target is OLDER than the version you have ($before). Going back can leave the"
    say "database ahead of the code. To undo an update, restore the backup made before it instead"
    say "(see \"Going back to an earlier version\" in docs/install/linux-service.md)."
    [ -t 0 ] || die "Going back to an older version needs you to confirm it: run this command yourself."
    ask "Type yes to switch anyway" ""; [ "$REPLY" = yes ] || die "Nothing was changed."
  fi
  if [ -n "$(env_get POSTGRES_PASSWORD)" ]; then
    cmd_backup
  else
    say "Your database is run elsewhere: make sure it has a recent backup before going on."
  fi
  if [ "$target" = "origin/main" ]; then
    if ! { git checkout -q main 2>/dev/null || git checkout -q -b main origin/main; }; then
      die "Couldn't switch to the main branch. Nothing was changed."
    fi
    git merge -q --ff-only origin/main || die "Download failed. Nothing was changed."
  else
    git -c advice.detachedHead=false checkout -q "$target" || die "Couldn't switch to $target. Nothing was changed."
  fi
  after="$(git describe --tags --always 2>/dev/null)"
  say "Updated from $before to $after. What changed (from CHANGELOG.md):"
  git diff "$before" HEAD -- CHANGELOG.md 2>/dev/null | sed -n 's/^+\([^+]\)/  \1/p' | head -n 40 || true
  install_python
  prepare_app
  write_units
  systemctl enable --now hicsum-nightly.timer >/dev/null 2>&1 || true
  systemctl enable --now hicsum-health.timer >/dev/null 2>&1 || true
  [ -z "$(env_get POSTGRES_PASSWORD)" ] || systemctl enable --now hicsum-verify.timer >/dev/null 2>&1 || true
  systemctl restart hicsum
  for _ in $(seq 1 30); do curl -fsS http://127.0.0.1:8000/healthz >/dev/null 2>&1 && break; sleep 1; done
  if manage smoke_test; then
    manage record_update updated --note "Updated from $before to $after; every check passed." >/dev/null 2>&1 || true
    say "Updated and restarted, and every check passed. To go back to $before, see \"Going back to an earlier version\" in docs/install/linux-service.md."
  else
    manage record_update failed --note "Updated from $before to $after, but the smoke test failed." >/dev/null 2>&1 || true
    say "WARNING: the site was updated but did not pass its checks. Check: journalctl -u hicsum -n 50"
    say "To go back to $before, see \"Going back to an earlier version\" in docs/install/linux-service.md."
  fi
}

cmd_status() {
  systemctl --no-pager status hicsum nginx | sed -n '1,12p'
  curl -fsS -H "Host: localhost" http://127.0.0.1:8000/healthz && say "  <- Hicsum answers"
  local f
  for f in offsite verify; do
    [ ! -f "$BACKUP_DIR/.$f-status" ] || say "Last $f: $(cat "$BACKUP_DIR/.$f-status")"
  done
}

cmd_sso() {
  need_root
  [ -f "$ENV_FILE" ] || die "Hicsum isn't installed here yet. Run: sudo $0 install"
  [ -t 0 ] || die "sso asks questions, so run it yourself in a terminal. To script it, set the SSO_* lines in .env (docs/single-sign-on.md)."
  local host protocol issuer client_id secret domains expires current
  host="$(env_get DJANGO_ALLOWED_HOSTS | cut -d, -f1)"
  [ -n "$host" ] && [ "$host" != "localhost" ] || host="attendance.example.edu"
  current="$(env_get SSO_PROTOCOL)"
  say "Single sign-on lets people use their institutional account (and its MFA)"
  say "instead of a Hicsum password. Full guide: docs/single-sign-on.md"
  [ -z "$current" ] || say "(Single sign-on is set up already ($current). Your answers replace those settings; press Ctrl-C to keep them.)"
  say ""
  say "Which kind? Your identity team knows. Microsoft Entra ID, Okta, Google and"
  say "Keycloak all do \"oidc\" (OpenID Connect); \"saml\" is the older standard."
  ask "Kind (oidc/saml)" "${current:-oidc}"; protocol="$REPLY"
  case "$protocol" in
    saml)
      say ""
      say "SAML needs your identity team's metadata (an XML address or file) rather than"
      say "answers typed here. Follow docs/single-sign-on.md (SAML); give your"
      say "identity team this address for responses:"
      say "  ACS: https://$host/sso/saml/campus/acs/"
      say "When they tell you the signing certificate's expiry date, record it in .env"
      say "as SSO_SECRET_EXPIRES=YYYY-MM-DD, so a check can warn before sign-in breaks."
      return 0
      ;;
    oidc) ;;
    *) die "Answer oidc or saml." ;;
  esac
  say ""
  say "Register Hicsum with your identity provider first. For Microsoft Entra ID:"
  say "  1. entra.microsoft.com  >  App registrations  >  New registration"
  say "  2. Name: Hicsum. Supported account types: this organization only."
  say "  3. Platform: Web. Redirect URI (exactly, with the ending /):"
  say "       https://$host/sso/oidc/campus/login/callback/"
  say "  4. After it is created: Certificates & secrets  >  New client secret."
  say "     Copy the secret VALUE right away (it is shown once) and note its expiry."
  say "  5. You need: the Directory (tenant) ID and the Application (client) ID,"
  say "     both on the app's Overview page, and that secret value."
  say "For Okta, Google or another provider, create an OIDC web application with the"
  say "same redirect URI; you need its issuer address, client ID and client secret."
  say ""
  ask "Microsoft Entra tenant ID (or, for another provider, the full issuer address)" ""
  issuer="$REPLY"
  [ -n "$issuer" ] || die "Nothing was changed."
  case "$issuer" in
    http://*|https://*) ;;
    *) issuer="https://login.microsoftonline.com/$issuer/v2.0" ;;
  esac
  ask "Application (client) ID" ""; client_id="$REPLY"
  [ -n "$client_id" ] || die "Nothing was changed."
  printf 'Client secret (typing stays hidden): '
  read -rs secret; printf '\n'
  [ -n "$secret" ] || die "Nothing was changed."
  say ""
  say "Only people whose email is at your institution should be able to sign in."
  ask "Allowed email domain(s), comma-separated" "${host#*.}"
  domains="$REPLY"
  [ -n "$domains" ] || die "An allowed domain is needed. (To really allow every domain, set SSO_ALLOW_ANY_DOMAIN=true in .env yourself.)"
  ask "When does the client secret expire? (YYYY-MM-DD, on the secret's page; blank to skip)" ""
  expires="$REPLY"
  env_set SSO_PROTOCOL oidc
  env_set SSO_OIDC_ISSUER "$issuer"
  env_set SSO_OIDC_CLIENT_ID "$client_id"
  env_set SSO_OIDC_CLIENT_SECRET "$secret"
  env_set SSO_ALLOWED_EMAIL_DOMAINS "$domains"
  [ -z "$expires" ] || env_set SSO_SECRET_EXPIRES "$expires"
  say ""
  say "Settings written. Restarting Hicsum..."
  systemctl restart hicsum
  say ""
  say "Test it now, BEFORE telling anyone: open https://$host/ in a private browser"
  say "window and use the new sign-in button. If it fails, the fixes for every common"
  say "error are in docs/single-sign-on.md (Troubleshooting); your password sign-in"
  say "still works throughout."
  say "Once it works, consider limiting passwords to administrators only:"
  say "  set LOCAL_LOGIN=admins-only in .env, then sudo systemctl restart hicsum"
}

cmd_support_bundle() {
  need_root
  local work out stamp f
  stamp="$(date +%Y-%m-%d-%H%M)"
  work="$(mktemp -d)"
  out="$APP_DIR/support-bundle-$stamp.tar.gz"
  {
    printf 'Hicsum support bundle, made %s on %s\n\n' "$(date)" "$(hostname)"
    version_info
    printf '\nuname: %s\n' "$(uname -a)"
    printf '\nDisk space:\n'; df -h "$APP_DIR" 2>/dev/null || true
    printf '\nMemory:\n'; free -h 2>/dev/null || true
  } > "$work/system.txt"
  systemctl --no-pager status hicsum hicsum-nightly.timer hicsum-backup.timer hicsum-verify.timer hicsum-health.timer nginx > "$work/services.txt" 2>&1 || true
  journalctl -u hicsum -n 400 --no-pager > "$work/log-app.txt" 2>&1 || true
  tail -n 200 /var/log/nginx/error.log > "$work/log-nginx.txt" 2>&1 || true
  if [ -f "$ENV_FILE" ]; then
    sed -E 's/^([A-Za-z0-9_]*(SECRET|PASSWORD|PASSPHRASE|TOKEN|KEY)[A-Za-z0-9_]*)=.+/\1=[hidden]/' "$ENV_FILE" > "$work/settings-redacted.env"
  fi
  ls -lt "$BACKUP_DIR"/hicsum-*.tar.gz* > "$work/backups.txt" 2>&1 || true
  for f in offsite verify; do
    [ ! -f "$BACKUP_DIR/.$f-status" ] || cp "$BACKUP_DIR/.$f-status" "$work/$f-status.txt"
  done
  curl -fsS -H "Host: localhost" http://127.0.0.1:8000/healthz > "$work/health.txt" 2>&1 \
    || printf 'Hicsum did not answer /healthz when this bundle was made.\n' >> "$work/health.txt"
  manage showmigrations --plan > "$work/migrations.txt" 2>&1 || true
  umask 077
  tar -C "$work" -czf "$out" .
  umask 022
  rm -rf "$work"
  say "Support bundle saved: $out ($(du -h "$out" | cut -f1))"
  say ""
  say "It holds NO passwords or secrets (they are replaced with [hidden]), but the"
  say "logs can mention people's names and addresses. Open it and look before you"
  say "send it: tar -tzf $(basename "$out") lists the files inside."
  say "Attach it when you ask for help: https://github.com/mrothlis/hicsum/issues"
}

cmd_uninstall() {
  need_root
  ask "This removes the Hicsum service and web server settings. Type DELETE to continue" ""
  [ "$REPLY" = DELETE ] || die "Nothing was changed."
  systemctl disable --now hicsum hicsum-nightly.timer hicsum-backup.timer hicsum-verify.timer hicsum-health.timer 2>/dev/null || true
  rm -f "$UNIT" "$NIGHTLY_UNIT" "$NIGHTLY_TIMER" "$BACKUP_UNIT" "$BACKUP_TIMER" "$VERIFY_UNIT" "$VERIFY_TIMER" "$MANAGE_BIN" /etc/nginx/sites-enabled/hicsum "$NGINX_SITE"
  systemctl daemon-reload; systemctl reload nginx 2>/dev/null || true
  say "Removed the service. Still on this server, for you to keep or delete:"
  say "  the folder $APP_DIR (with .env and backups)"
  say "  a local PostgreSQL database, if you chose one: sudo -u postgres dropdb hicsum"
}

CMD="${1:-help}"
case "$CMD" in
  install) cmd_install ;;
  update) shift; cmd_update "$@" ;;
  status) cmd_status ;;
  backup) cmd_backup ;;
  restore) shift; cmd_restore "$@" ;;
  verify-backup) shift; cmd_verify_backup "$@" ;;
  sso) cmd_sso ;;
  support-bundle) cmd_support_bundle ;;
  uninstall) cmd_uninstall ;;
  *) say "Usage: sudo $0 install | update [--to vX.Y.Z] | status | backup | restore FILE [--with-files] | verify-backup [FILE] | sso | support-bundle | uninstall"; [ "$CMD" = help ] ;;
esac
