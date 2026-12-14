#!/usr/bin/env bash
# Hicsum helper: one command for every everyday task on a server.
#
#   sudo ./hicsum.sh help
#
# Full instructions: docs/install/linux-docker.md
set -euo pipefail

cd "$(dirname "$0")"
HERE="$(pwd)"
ENV_FILE="$HERE/.env"
BACKUP_DIR="${BACKUP_DIR:-$HERE/backups}"
BACKUP_KEEP="${BACKUP_KEEP:-}"
# Optional: a file holding a passphrase. When set, every backup is encrypted
# (AES-256) and only that passphrase can restore it. Keep a copy of the
# passphrase somewhere safe OFF this server, or the backups are useless.
BACKUP_PASSPHRASE_FILE="${BACKUP_PASSPHRASE_FILE:-}"
CRON_FILE="/etc/cron.d/hicsum"
LOG_FILE="/var/log/hicsum.log"

say()  { printf '%s\n' "$*"; }
ok()   { printf '  OK       %s\n' "$*"; }
bad()  { printf '  PROBLEM  %s\n' "$*"; PROBLEMS=$((PROBLEMS + 1)); }
note() { printf '  NOTE     %s\n' "$*"; }
die()  { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
PROBLEMS=0

usage() {
  cat <<'EOF'
Usage: sudo ./hicsum.sh COMMAND

Setting up
  install-docker   Install Docker Engine and Docker Compose (Ubuntu or Debian)
  configure        Answer a few questions and write the settings file (.env)
  start            Build and start Hicsum (also applies database updates)
  create-admin     Create an administrator login
  check            Check that everything is working, and say how to fix what isn't

Everyday
  status           Show whether each part is running
  logs [PART]      Show recent log lines (PART: app, jobs, db or caddy)
  stop             Stop Hicsum (your data is kept)
  restart          Stop, then start
  sync-rosters     Read the registrar's roster files now (if ROSTER_CSV_DIR is set)
  manage ARGS      Run any "python manage.py" command, e.g. manage purge_expired_terms --dry-run
  demo             Load fictional sample data and logins (test installs only)

Keeping it safe
  backup           Save the database and settings to backups/
  restore FILE [--with-files]
                   Put back a backup made by "backup" (replaces the database). With
                   --with-files, also put back the data folder, and save the backup's
                   settings as .env.from-backup for you to compare with .env
  schedule-jobs    Run a backup every night (the nightly attendance jobs already run
                   in the "jobs" container)
  update [--to vX.Y.Z]
                   Back up, download the newest released version (or the one named),
                   and restart

Removing
  uninstall        Delete Hicsum's containers and database from this server
EOF
}

# --- helpers ---------------------------------------------------------------

need_docker() {
  command -v docker >/dev/null 2>&1 || die "Docker is not installed. Run: sudo ./hicsum.sh install-docker"
  if ! docker info >/dev/null 2>&1; then
    if [ "$(id -u)" -ne 0 ]; then
      die "This command needs administrator rights. Type sudo in front: sudo ./hicsum.sh $CMD"
    fi
    die "Docker is installed but not running. Run: sudo systemctl start docker"
  fi
  docker compose version >/dev/null 2>&1 || die "Docker Compose is missing. Run: sudo ./hicsum.sh install-docker"
}

need_env() {
  [ -f "$ENV_FILE" ] || die "There is no settings file yet. Run: sudo ./hicsum.sh configure"
}

env_get() {  # env_get NAME -> value from .env, or empty
  [ -f "$ENV_FILE" ] || return 0
  sed -n "s/^$1=//p" "$ENV_FILE" | tail -n 1
}

dc() { docker compose "$@"; }

app_running() { [ -n "$(dc ps --status running -q app 2>/dev/null)" ]; }

random_string() {  # random_string LENGTH  (letters and digits only)
  local s=""
  while [ "${#s}" -lt "$1" ]; do
    s="$s$(head -c 512 /dev/urandom | LC_ALL=C tr -dc 'A-Za-z0-9')"
  done
  printf '%s' "${s:0:$1}"
}

first_host() {
  local hosts; hosts="$(env_get DJANGO_ALLOWED_HOSTS)"
  printf '%s' "${hosts%%,*}"
}

# Ask a question; $3 is the default. Answer goes in REPLY.
ask() {
  local prompt="$1" default="${2:-}"
  if [ -n "$default" ]; then
    printf '%s [%s]: ' "$prompt" "$default"
  else
    printf '%s: ' "$prompt"
  fi
  read -r REPLY || REPLY=""
  [ -n "$REPLY" ] || REPLY="$default"
}

wait_for_app() {  # wait until the app answers, up to ~3 minutes
  local code
  for _ in $(seq 1 90); do
    code="$(dc exec -T app python -c "import urllib.request,sys
try:
    r = urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/accounts/login/', headers={'Host': 'localhost', 'X-Forwarded-Proto': 'https'}), timeout=5)
    print(r.status)
except urllib.error.HTTPError as e:
    print(e.code)
except Exception:
    print(0)" 2>/dev/null || true)"
    if [ "$code" = "200" ]; then return 0; fi
    sleep 2
  done
  return 1
}

# --- commands --------------------------------------------------------------

cmd_install_docker() {
  [ "$(id -u)" -eq 0 ] || die "Type sudo in front: sudo ./hicsum.sh install-docker"
  if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    say "Docker and Docker Compose are already installed:"
    docker --version; docker compose version
    systemctl enable --now docker >/dev/null 2>&1 || true
    return 0
  fi
  [ -f /etc/os-release ] || die "Can't tell which Linux this is. Install Docker by hand: https://docs.docker.com/engine/install/"
  # shellcheck disable=SC1091
  . /etc/os-release
  case "${ID:-}" in
    ubuntu|debian) ;;
    *) die "This helper knows Ubuntu and Debian. For ${PRETTY_NAME:-this system}, follow https://docs.docker.com/engine/install/" ;;
  esac
  say "Installing Docker from Docker's official package repository (about 2 minutes)..."
  apt-get update
  apt-get install -y ca-certificates curl
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  printf 'deb [arch=%s signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/%s %s stable\n' \
    "$(dpkg --print-architecture)" "$ID" "${VERSION_CODENAME:-${UBUNTU_CODENAME:-}}" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  systemctl enable --now docker >/dev/null 2>&1 || true
  say ""
  docker --version
  docker compose version
  say ""
  say "Docker is installed. Next: sudo ./hicsum.sh configure"
}

cmd_configure() {
  local host="" https="" tz="" assume_yes=no
  while [ $# -gt 0 ]; do
    case "$1" in
      --host) host="$2"; shift 2 ;;
      --https) https="$2"; shift 2 ;;
      --timezone) tz="$2"; shift 2 ;;
      --yes|-y) assume_yes=yes; shift ;;
      *) die "Unknown option for configure: $1" ;;
    esac
  done

  local secret dbpass new_install=no backup_lines=""
  secret="$(env_get DJANGO_SECRET_KEY)"
  dbpass="$(env_get POSTGRES_PASSWORD)"
  [ -f "$ENV_FILE" ] || new_install=yes
  if [ -f "$ENV_FILE" ]; then
    local copy; copy="$ENV_FILE.backup-$(date +%Y%m%d-%H%M%S)"
    cp "$ENV_FILE" "$copy"
    say "You already have a settings file. A copy is saved as $(basename "$copy")."
    say "Your secret key and database password are kept as they are."
    say ""
  fi
  case "$secret" in ""|change-me*) secret="$(random_string 64)" ;; esac
  # The database keeps the password it was first created with, so only make a
  # new one if no database exists yet.
  if [ -z "$dbpass" ] || [ "$dbpass" = "hicsum" ]; then
    if docker volume ls -q 2>/dev/null | grep -qx "$(basename "$HERE" | tr '[:upper:]' '[:lower:]' | tr -cd 'a-z0-9_-')_pgdata"; then
      dbpass="${dbpass:-hicsum}"
      note "A database already exists, so its password is left as it was."
    else
      dbpass="$(random_string 32)"
    fi
  fi

  # Suggest the current answers when the settings file already exists.
  if [ -z "$host" ]; then
    host="$(env_get SITE_ADDRESS)"
    [ "$host" != "localhost" ] || host=""
  fi
  if [ -z "$https" ] && [ -n "$host" ] && [ -f "$ENV_FILE" ]; then
    if [ -n "$(env_get COMPOSE_PROFILES)" ]; then https="$(env_get HTTPS_MODE)"; else https="none"; fi
  fi

  if [ "$assume_yes" = no ]; then
    say "Hicsum setup. Press Enter to accept the suggestion in [brackets]."
    say ""
    say "1. Web address"
    say "   The name people will type to reach Hicsum, without https://"
    say "   For example: attendance.example.edu"
    say "   Leave it blank (or type localhost) for a test that only works on this computer."
    ask "   Web address" "$host"; host="$REPLY"
    say ""
  fi
  host="${host#https://}"; host="${host#http://}"; host="${host%%/*}"
  host="$(printf '%s' "$host" | tr '[:upper:]' '[:lower:]')"
  [ -n "$host" ] || host="localhost"

  if [ -z "$https" ]; then
    if [ "$host" = "localhost" ]; then https="none"; else https="automatic"; fi
  fi
  if [ "$assume_yes" = no ] && [ "$host" != "localhost" ]; then
    say "2. How should HTTPS (the padlock) work?"
    say "   automatic        Free certificate from Let's Encrypt. The web address must be"
    say "                    in public DNS, pointing at this server, with ports 80 and 443 open"
    say "                    to the internet."
    say "   own-certificate  Your institution gives you certificate files (see docs/install/linux-docker.md)."
    say "   test-certificate A certificate made on this server. Browsers show a warning."
    say "                    Fine for a test; not for real use."
    say "   none             Another web server or load balancer in front already does HTTPS."
    ask "   HTTPS" "$https"; https="$REPLY"
    say ""
  fi
  case "$https" in
    automatic|own-certificate|test-certificate|none) ;;
    *) die "HTTPS must be one of: automatic, own-certificate, test-certificate, none" ;;
  esac

  [ -n "$tz" ] || tz="$(env_get TIME_ZONE)"
  [ -n "$tz" ] || tz="America/New_York"
  if [ "$assume_yes" = no ]; then
    say "3. Time zone of your institution, as a name like America/New_York, America/Chicago,"
    say "   America/Denver, America/Los_Angeles or Europe/London."
    ask "   Time zone" "$tz"; tz="$REPLY"
    say ""
  fi
  if [ -d /usr/share/zoneinfo ] && [ ! -f "/usr/share/zoneinfo/$tz" ]; then
    die "\"$tz\" isn't a time zone name. Examples: America/New_York, America/Chicago."
  fi

  local hosts origins profiles="" app_port="127.0.0.1:8000" proxy=true redirect=true
  if [ "$host" = "localhost" ]; then
    hosts="localhost,127.0.0.1"; origins="http://localhost:8000,http://127.0.0.1:8000"
    proxy=false; redirect=false; https="none"
  else
    hosts="$host,localhost,127.0.0.1"; origins="https://$host"
    [ "$https" = "none" ] || profiles="https"
    if [ "$https" = "none" ]; then
      redirect=false
      local other="no"
      case "$(env_get APP_PORT)" in 0.0.0.0:*) other="yes"; app_port="0.0.0.0:8000" ;; esac
      if [ "$assume_yes" = no ]; then
        say "4. Is the web server that does HTTPS on another computer? (yes/no)"
        ask "   Another computer" "$other"
        case "$REPLY" in y|Y|yes|YES|Yes) app_port="0.0.0.0:8000" ;; *) app_port="127.0.0.1:8000" ;; esac
        say ""
      fi
    fi
  fi
  local https_mode="$https"; [ "$https_mode" != "none" ] || https_mode="automatic"
  local site_url="https://$host"; [ "$host" != "localhost" ] || site_url="http://localhost:8000"

  # Keep anything else the file already had (mail, sign-in and so on).
  local keep=""
  if [ -f "$ENV_FILE" ]; then
    keep="$(grep -Ev '^(#|$|DJANGO_SECRET_KEY=|DJANGO_DEBUG=|DJANGO_ALLOWED_HOSTS=|DJANGO_CSRF_TRUSTED_ORIGINS=|DJANGO_BEHIND_HTTPS_PROXY=|DJANGO_SSL_REDIRECT=|DATABASE_URL=|POSTGRES_PASSWORD=|TIME_ZONE=|COMPOSE_PROFILES=|SITE_ADDRESS=|HTTPS_MODE=|APP_PORT=|HICSUM_SITE_URL=)' "$ENV_FILE" || true)"
  fi
  # A new install starts with every optional setting from .env.example (from
  # "Look and feel" on), with its explanations.
  [ -n "$keep" ] || keep="$(sed -n '/^# --- Look and feel/,$p' "$HERE/.env.example" 2>/dev/null || true)"

  # New installs encrypt their backups: backups hold this settings file (with
  # its secret key and database password) and students' attendance records.
  # Existing installs keep what they had; see docs/security.md, Backups.
  local passfile="$HERE/backup-passphrase"
  if [ "$new_install" = yes ] && ! printf '%s\n' "$keep" | grep -q '^BACKUP_PASSPHRASE_FILE='; then
    [ -f "$passfile" ] || (umask 077; random_string 48 > "$passfile")
    chmod 600 "$passfile"
    backup_lines="# --- Backups: encrypted with the passphrase in this file. Keep a copy of it somewhere safe. ---
BACKUP_PASSPHRASE_FILE=$passfile"
  fi

  umask 077
  cat > "$ENV_FILE" <<EOF
# Hicsum settings, written by "hicsum.sh configure" on $(date +%Y-%m-%d).
# Every setting is explained in docs/install/linux-docker.md (Appendix B).
# Keep this file private: it holds passwords. After changing it, run:
#   sudo ./hicsum.sh restart

# --- Web address and HTTPS ---
SITE_ADDRESS=$host
DJANGO_ALLOWED_HOSTS=$hosts
DJANGO_CSRF_TRUSTED_ORIGINS=$origins
HICSUM_SITE_URL=$site_url
DJANGO_BEHIND_HTTPS_PROXY=$proxy
DJANGO_SSL_REDIRECT=$redirect
COMPOSE_PROFILES=$profiles
HTTPS_MODE=$https_mode
APP_PORT=$app_port

# --- Security (generated; never share these) ---
DJANGO_SECRET_KEY=$secret
DJANGO_DEBUG=false
POSTGRES_PASSWORD=$dbpass
DATABASE_URL=postgres://hicsum:$dbpass@db:5432/hicsum

# --- Institution ---
TIME_ZONE=$tz

# --- Everything else (check-in, records, alert emails, sign-in, rosters) ---
$keep

$backup_lines
EOF
  umask 022
  chmod 600 "$ENV_FILE"

  mkdir -p data/rosters data/certs
  chown -R 1000:1000 data/rosters 2>/dev/null || true

  say "Settings saved in .env"
  say ""
  say "  Web address:  $host"
  say "  HTTPS:        $https"
  say "  Time zone:    $tz"
  say ""
  if [ "$https" = "own-certificate" ]; then
    say "Before starting, copy your certificate files to:"
    say "  $HERE/data/certs/certificate.pem"
    say "  $HERE/data/certs/private-key.pem"
    say ""
  fi
  if [ -n "$backup_lines" ]; then
    say "Backups will be encrypted. The passphrase is in:"
    say "  $passfile"
    say "IMPORTANT: copy that passphrase to a safe place now (your password manager or"
    say "your IT department's secrets vault). Without it, nobody can restore a backup,"
    say "for example after this server is lost. Show it with:  sudo cat $passfile"
    say ""
  elif [ -z "$(env_get BACKUP_PASSPHRASE_FILE)" ]; then
    note "Backups are not encrypted. To encrypt them, see docs/security.md (Backups)."
    say ""
  fi
  say "Next: sudo ./hicsum.sh start"
}

cmd_start() {
  need_docker; need_env
  if [ "$(env_get HTTPS_MODE)" = "own-certificate" ] && [ -n "$(env_get COMPOSE_PROFILES)" ]; then
    [ -f data/certs/certificate.pem ] && [ -f data/certs/private-key.pem ] || \
      die "HTTPS is set to own-certificate, but data/certs/certificate.pem and data/certs/private-key.pem are not both there yet."
  fi
  say "Building and starting Hicsum. The first time takes a few minutes..."
  dc up -d --build --remove-orphans
  say ""
  say "Waiting for Hicsum to answer..."
  if wait_for_app; then
    say ""
    local host; host="$(env_get SITE_ADDRESS)"
    if [ -z "$host" ] || [ "$host" = "localhost" ]; then
      say "Hicsum is running at http://localhost:8000"
    elif [ -n "$(env_get COMPOSE_PROFILES)" ]; then
      say "Hicsum is running at https://$host"
    else
      say "Hicsum is running on port 8000 of this server, for your HTTPS web server to pass to."
    fi
  else
    say ""
    say "Hicsum did not answer within 3 minutes. The last log lines:"
    dc logs --tail 40 app || true
    die "See the Troubleshooting part of docs/install/linux-docker.md, or run: sudo ./hicsum.sh check"
  fi
}

cmd_stop()    { need_docker; dc down; say "Stopped. Your data is kept. Start again with: sudo ./hicsum.sh start"; }
cmd_restart() { need_docker; need_env; dc down; cmd_start; }
cmd_status()  { need_docker; dc ps -a; }
cmd_logs()    { need_docker; dc logs --tail 200 "$@"; }

cmd_manage() {
  need_docker; need_env
  app_running || die "Hicsum isn't running. Start it first: sudo ./hicsum.sh start"
  if [ -t 0 ]; then dc exec app python manage.py "$@"; else dc exec -T app python manage.py "$@"; fi
}

cmd_create_admin() {
  say "Choose a username, an email (optional; press Enter to skip) and a strong password."
  say "The password doesn't show while you type. That's normal."
  cmd_manage createsuperuser
}

cmd_sync_rosters() {
  [ -n "$(env_get ROSTER_CSV_DIR)" ] || die "ROSTER_CSV_DIR isn't set in .env, so there are no roster files to read (see docs/rosters.md)."
  cmd_manage sync_rosters "$@"
}

cmd_demo() {
  say "This loads FICTIONAL sample courses and creates sample logins."
  say "Use it only on a test install, never on the real one."
  if [ -t 0 ]; then ask "Type yes to continue" ""; [ "$REPLY" = "yes" ] || die "Nothing was changed."; fi
  local pw; pw="$(random_string 16)"
  cmd_manage load_demo --yes --password "$pw"
  say ""
  say "Sample logins: demo.instructor, demo.ta, demo.student and demo.admin"
  say "Password for all of them: $pw"
}

cmd_backup() {
  need_docker; need_env
  [ -n "$(dc ps --status running -q db 2>/dev/null)" ] || die "The database isn't running. Start it first: sudo ./hicsum.sh start"
  mkdir -p "$BACKUP_DIR"; chmod 700 "$BACKUP_DIR"
  local stamp work file
  stamp="$(date +%Y-%m-%d-%H%M%S)"
  work="$(mktemp -d)"
  file="$BACKUP_DIR/hicsum-$stamp.tar.gz"
  dc exec -T db pg_dump -U hicsum --clean --if-exists --no-owner hicsum > "$work/database.sql" \
    || { rm -rf "$work"; die "The database backup failed."; }
  [ -s "$work/database.sql" ] || { rm -rf "$work"; die "The database backup came out empty."; }
  cp "$ENV_FILE" "$work/settings.env"
  [ -d data ] && tar -C "$HERE" -cf "$work/data.tar" data 2>/dev/null || true
  version_info > "$work/VERSION.txt"
  {
    printf 'Hicsum backup made %s on %s\n' "$(date)" "$(hostname)"
    cat "$work/VERSION.txt"
    printf 'Restore with: sudo ./hicsum.sh restore %s\n' "$(basename "$file")"
    printf 'Add --with-files to also put back the data folder and see the saved settings.\n'
  } > "$work/README.txt"
  umask 077
  tar -C "$work" -czf "$file" .
  if [ -z "$BACKUP_PASSPHRASE_FILE" ]; then
    say ""
    say "*******************************************************************************"
    say "WARNING: this backup is NOT encrypted."
    say "It holds your settings file (secret key and database password) and every"
    say "student's attendance record. Anyone who gets a copy can read them."
    say "To encrypt backups from now on, see docs/security.md (Backups)."
    say "*******************************************************************************"
    say ""
  fi
  if [ -n "$BACKUP_PASSPHRASE_FILE" ]; then
    [ -r "$BACKUP_PASSPHRASE_FILE" ] || { rm -rf "$work" "$file"; die "Can't read BACKUP_PASSPHRASE_FILE ($BACKUP_PASSPHRASE_FILE)."; }
    openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -md sha256 -salt -pass "file:$BACKUP_PASSPHRASE_FILE" \
      -in "$file" -out "$file.enc" || { rm -rf "$work" "$file" "$file.enc"; die "Encrypting the backup failed."; }
    rm -f "$file"; file="$file.enc"
  fi
  umask 022
  rm -rf "$work"
  # Keep only the newest BACKUP_KEEP backups.
  ls -1t "$BACKUP_DIR"/hicsum-*.tar.gz* 2>/dev/null | tail -n +"$((BACKUP_KEEP + 1))" | while read -r old; do rm -f "$old"; done
  say "Backup saved: $file ($(du -h "$file" | cut -f1))"
  say "Copy backups to another place too (another server or storage), in case this server is lost."
}

cmd_restore() {
  need_docker; need_env
  local file="" with_files=no arg
  for arg in "$@"; do
    case "$arg" in
      --with-files) with_files=yes ;;
      -*) die "Unknown option: $arg" ;;
      *) file="$arg" ;;
    esac
  done
  [ -n "$file" ] || { say "Backups on this server:"; ls -1t "$BACKUP_DIR"/hicsum-*.tar.gz* 2>/dev/null || say "  (none)"; die "Say which one: sudo ./hicsum.sh restore backups/hicsum-DATE.tar.gz"; }
  [ -f "$file" ] || [ ! -f "$BACKUP_DIR/$file" ] || file="$BACKUP_DIR/$file"
  [ -f "$file" ] || die "Can't find $file"
  local work; work="$(mktemp -d)"
  if [ "${file%.enc}" != "$file" ]; then
    [ -r "${BACKUP_PASSPHRASE_FILE:-}" ] || { rm -rf "$work"; die "This backup is encrypted. Set BACKUP_PASSPHRASE_FILE to the file with its passphrase."; }
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -md sha256 -pass "file:$BACKUP_PASSPHRASE_FILE" \
      -in "$file" -out "$work/backup.tar.gz" || { rm -rf "$work"; die "Couldn't decrypt the backup: wrong passphrase?"; }
    tar -C "$work" -xzf "$work/backup.tar.gz" || { rm -rf "$work"; die "That file isn't a Hicsum backup."; }
  else
    tar -C "$work" -xzf "$file" || { rm -rf "$work"; die "That file isn't a Hicsum backup."; }
  fi
  [ -s "$work/database.sql" ] || { rm -rf "$work"; die "That file isn't a Hicsum backup (no database.sql inside)."; }
  compare_versions "$work/VERSION.txt"
  say "This REPLACES everything in Hicsum's database with the backup:"
  say "  $file"
  [ "$with_files" = no ] || say "It also puts back the files in the data folder from the backup."
  if [ -t 0 ]; then ask "Type yes to continue" ""; [ "$REPLY" = "yes" ] || { rm -rf "$work"; die "Nothing was changed."; }; fi
  say "Making a safety backup of the current data first..."
  cmd_backup
  dc up -d db
  for _ in $(seq 1 30); do dc exec -T db pg_isready -U hicsum >/dev/null 2>&1 && break; sleep 2; done
  dc stop app >/dev/null 2>&1 || true
  dc exec -T db psql -U hicsum -d hicsum -v ON_ERROR_STOP=1 -q < "$work/database.sql" >/dev/null \
    || { rm -rf "$work"; die "Restoring the database failed. Your safety backup is the newest file in $BACKUP_DIR."; }
  say "Database restored."
  if [ "$with_files" = yes ]; then restore_files "$work"; fi
  rm -rf "$work"
  say "Starting Hicsum..."
  cmd_start
}

# What this copy of Hicsum is: the release (or commit) and its newest database migration.
version_info() {
  local version migration
  version="$(git -C "$HERE" describe --tags --always --dirty 2>/dev/null || echo unknown)"
  migration="$(find "$HERE/hicsum/migrations" -maxdepth 1 -name '0*.py' 2>/dev/null | sort | tail -n 1)"
  migration="$(basename "${migration:-unknown}" .py)"
  printf 'version=%s\nmigration=%s\n' "$version" "$migration"
}

# compare_versions FILE: warn when a backup was made by a different version than this one.
compare_versions() {
  local saved="$1" theirs ours their_mig our_mig
  if [ ! -f "$saved" ]; then
    note "This backup doesn't say which Hicsum version made it (it is older than this check)."
    return 0
  fi
  theirs="$(sed -n 's/^version=//p' "$saved")"; their_mig="$(sed -n 's/^migration=//p' "$saved")"
  ours="$(version_info | sed -n 's/^version=//p')"; our_mig="$(version_info | sed -n 's/^migration=//p')"
  if [ "$their_mig" != "$our_mig" ] || [ "$theirs" != "$ours" ]; then
    say ""
    say "WARNING: this backup was made by Hicsum $theirs (database $their_mig)."
    say "         This server now runs $ours (database $our_mig)."
    if [ "$their_mig" \> "$our_mig" ]; then
      say "         The backup is from a NEWER version. Switch this server to that version first:"
      say "           sudo ./hicsum.sh update --to ${theirs%%-*}"
      say "         then run this restore again. See "Undo an update" in docs/install/linux-docker.md."
      [ -t 0 ] || die "Not restoring a backup from a newer version without you there to confirm it."
    else
      say "         The backup is from an older version. That is fine: Hicsum updates the"
      say "         restored database to this version when it starts."
    fi
    say ""
  fi
}

# restore_files WORKDIR: put back data/ and save the backup's settings beside .env.
restore_files() {
  local work="$1"
  if [ -f "$work/data.tar" ]; then
    tar -C "$HERE" -xf "$work/data.tar" || die "Putting back the data folder failed. The database is already restored."
    say "Data folder restored (files in the backup replaced the ones with the same name)."
  else
    note "This backup has no data folder in it."
  fi
  if [ -f "$work/settings.env" ]; then
    (umask 077 && cp "$work/settings.env" "$HERE/.env.from-backup")
    say ""
    say "The settings saved in the backup are in .env.from-backup. Your current .env was NOT changed."
    say "Compare them with:  diff .env .env.from-backup"
    say "Copy over any line you need (for example DJANGO_SECRET_KEY when moving to a new server),"
    say "then run: sudo ./hicsum.sh restart"
  fi
}

cmd_schedule_jobs() {
  [ "$(id -u)" -eq 0 ] || die "Type sudo in front: sudo ./hicsum.sh schedule-jobs"
  [ $# -eq 0 ] || die "schedule-jobs takes no options."
  {
    printf '# Hicsum scheduled jobs, written by hicsum.sh schedule-jobs. Times are server time.\n'
    printf '# The attendance jobs (roster files, alert emails, retention) run in the "jobs" container.\n'
    printf 'SHELL=/bin/bash\nPATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin\n'
    printf '30 1 * * * root %q backup >> %s 2>&1\n' "$HERE/hicsum.sh" "$LOG_FILE"
  } > "$CRON_FILE"
  chmod 644 "$CRON_FILE"
  say "Every night at 1:30 AM (server time) this server will back up Hicsum to"
  say "$BACKUP_DIR, keeping the newest $BACKUP_KEEP. What it did goes to $LOG_FILE"
  say "To see the schedule: cat $CRON_FILE"
}

# The newest release tag (v1.2.3), or nothing when there are no releases yet.
newest_release() { git tag -l 'v*' --sort=-v:refname | head -n 1; }

cmd_update() {
  need_docker; need_env
  local to=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --to) to="${2:-}"; [ -n "$to" ] || die "Say which version: --to v1.2.3"; shift 2 ;;
      --to=*) to="${1#--to=}"; shift ;;
      *) die "Unknown option: $1 (try: sudo ./hicsum.sh update --to v1.2.3)" ;;
    esac
  done
  git rev-parse --git-dir >/dev/null 2>&1 || die "This folder wasn't downloaded with git, so update by downloading the new version by hand (see docs/install/linux-docker.md)."
  if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    git status --short --untracked-files=no
    die "Files that came with Hicsum were changed on this server (listed above). Undo them with: sudo git checkout -- . and run update again. Put customizations in .env or a theme folder (THEME_DIR) instead."
  fi
  say "Checking for new versions..."
  git fetch --tags --quiet origin || die "Download failed. Check this server's internet access and try again."
  local target
  if [ -n "$to" ]; then
    git rev-parse -q --verify "refs/tags/$to" >/dev/null || { say "Released versions:"; git tag -l 'v*' --sort=-v:refname | head -n 10; die "There is no version called $to."; }
    target="$to"
  else
    target="$(newest_release)"
    if [ -z "$target" ]; then
      note "No released versions yet, so this follows the newest code on the main branch,"
      note "which may include changes still being tested."
      target="origin/main"
    fi
  fi
  local before after
  before="$(git describe --tags --always 2>/dev/null)"
  if [ "$(git rev-parse HEAD)" = "$(git rev-parse "$target^{commit}")" ]; then
    say "You already have $target ($before). Nothing to download."
    return 0
  fi
  if git merge-base --is-ancestor "$target" HEAD 2>/dev/null; then
    say "WARNING: $target is OLDER than the version you have ($before)."
    say "Going back can leave the database ahead of the code. To undo an update, restore"
    say "the backup made before it instead (see "Undo an update" in docs/install/linux-docker.md)."
    [ -t 0 ] || die "Going back to an older version needs you to confirm it: run this command yourself, not from a script."
    ask "Type yes to switch anyway" ""; [ "$REPLY" = "yes" ] || die "Nothing was changed."
  fi
  if app_running; then
    say "Backing up first..."; cmd_backup
  fi
  if [ "$target" = "origin/main" ]; then
    if ! { git checkout -q main 2>/dev/null || git checkout -q -b main origin/main; }; then
      die "Couldn't switch to the main branch. Nothing was changed."
    fi
    git merge -q --ff-only origin/main || die "Couldn't download the newest code. Nothing was changed."
  else
    git -c advice.detachedHead=false checkout -q "$target" || die "Couldn't switch to $target. Nothing was changed."
  fi
  after="$(git describe --tags --always 2>/dev/null)"
  say "Updated from $before to $after."
  say "What changed (from CHANGELOG.md):"
  git diff "$before" HEAD -- CHANGELOG.md 2>/dev/null | sed -n 's/^+\([^+]\)/  \1/p' | head -n 40 || true
  say "To go back to $before later, follow "Undo an update" in docs/install/linux-docker.md."
  cmd_start
}

cmd_uninstall() {
  need_docker
  say "This deletes Hicsum's containers, its database and its HTTPS certificates"
  say "from this server. Backups in $BACKUP_DIR and this folder are left for you to delete."
  ask "Type DELETE (capitals) to continue" ""
  [ "$REPLY" = "DELETE" ] || die "Nothing was changed."
  if [ -f "$ENV_FILE" ]; then
    COMPOSE_PROFILES=https dc down -v --rmi local --remove-orphans || true
  else
    docker compose --env-file /dev/null down -v --rmi local --remove-orphans || true
  fi
  rm -f "$CRON_FILE"
  say ""
  say "Hicsum is removed from Docker. To finish:"
  say "  1. Copy any backups you want to keep off this server, from $BACKUP_DIR"
  say "  2. Delete this folder:  cd / && sudo rm -rf $HERE"
}

cmd_check() {
  say "Checking Hicsum..."
  say ""
  if ! command -v docker >/dev/null 2>&1; then bad "Docker is not installed. Fix: sudo ./hicsum.sh install-docker"; summary; return; fi
  if ! docker info >/dev/null 2>&1; then
    if [ "$(id -u)" -ne 0 ]; then bad "Can't reach Docker. Run this with sudo in front."; else bad "Docker isn't running. Fix: sudo systemctl start docker"; fi
    summary; return
  fi
  ok "Docker $(docker version --format '{{.Server.Version}}' 2>/dev/null) is running"
  if [ ! -f "$ENV_FILE" ]; then bad "No settings file (.env). Fix: sudo ./hicsum.sh configure"; summary; return; fi
  ok "Settings file .env exists"

  local key; key="$(env_get DJANGO_SECRET_KEY)"
  case "$key" in ""|change-me*) bad "DJANGO_SECRET_KEY isn't set. Fix: sudo ./hicsum.sh configure" ;;
    *) if [ "${#key}" -lt 32 ]; then bad "DJANGO_SECRET_KEY is too short. Fix: sudo ./hicsum.sh configure"; else ok "Secret key is set"; fi ;;
  esac
  [ "$(env_get DJANGO_DEBUG)" = "true" ] && bad "DJANGO_DEBUG is true. Set it to false in .env, then restart."
  local pw url; pw="$(env_get POSTGRES_PASSWORD)"; url="$(env_get DATABASE_URL)"
  case "$url" in
    *"@db:5432/"*) case "$url" in *":$pw@db:5432/"*) ok "Database password matches in both places" ;;
                     *) bad "POSTGRES_PASSWORD and the password inside DATABASE_URL differ in .env. Make them the same." ;; esac ;;
    *) note "Using an outside database: ${url%%://*}://..." ;;
  esac

  local svc
  for svc in db app; do
    if [ -n "$(dc ps --status running -q "$svc" 2>/dev/null)" ]; then ok "The $svc container is running"
    else bad "The $svc container isn't running. Fix: sudo ./hicsum.sh start (then: sudo ./hicsum.sh logs $svc)"; fi
  done
  if [ -n "$(env_get COMPOSE_PROFILES)" ]; then
    if [ -n "$(dc ps --status running -q caddy 2>/dev/null)" ]; then ok "The caddy (HTTPS) container is running"
    else bad "The caddy (HTTPS) container isn't running. Fix: sudo ./hicsum.sh start (then: sudo ./hicsum.sh logs caddy)"; fi
  fi

  if app_running; then
    if wait_for_app_once; then ok "Hicsum answers web requests"; else bad "Hicsum isn't answering. See: sudo ./hicsum.sh logs app"; fi
    local pending
    pending="$(dc exec -T app python manage.py showmigrations --plan 2>/dev/null | grep -c '\[ \]' || true)"
    if [ "${pending:-0}" = "0" ]; then ok "Database is up to date"; else bad "$pending database updates are waiting. Fix: sudo ./hicsum.sh restart"; fi
    local counts
    counts="$(dc exec -T app python manage.py shell -c "
from django.contrib.auth import get_user_model
from hicsum.models import Term, Section
print(get_user_model().objects.filter(is_superuser=True).count(), Term.objects.count(), Section.objects.count())" 2>/dev/null | tail -n 1 || true)"
    if [ -n "$counts" ]; then
      set -- $counts
      if [ "$1" -gt 0 ]; then ok "$1 administrator login(s)"; else bad "No administrator yet. Fix: sudo ./hicsum.sh create-admin"; fi
      if [ "$3" -gt 0 ]; then ok "$2 term(s) and $3 section(s) so far"; else note "No terms or sections yet (see docs/install/set-up.md)"; fi
    fi
    if [ -n "$(dc ps --status running -q jobs 2>/dev/null)" ]; then ok "The jobs container (nightly attendance jobs) is running"
    else bad "The jobs container isn't running. Fix: sudo ./hicsum.sh start (then: sudo ./hicsum.sh logs jobs)"; fi
  fi

  local host; host="$(env_get SITE_ADDRESS)"
  if [ -n "$(env_get COMPOSE_PROFILES)" ] && [ -n "$host" ] && command -v curl >/dev/null 2>&1; then
    local opts=(-s -o /dev/null -w '%{http_code}' --max-time 15 --resolve "$host:443:127.0.0.1")
    local code; code="$(curl "${opts[@]}" "https://$host/accounts/login/" 2>/dev/null || true)"
    if [ "$code" = "200" ]; then
      ok "https://$host works, with a trusted certificate"
    else
      code="$(curl -k "${opts[@]}" "https://$host/accounts/login/" 2>/dev/null || true)"
      if [ "$code" = "200" ] && [ "$(env_get HTTPS_MODE)" = "test-certificate" ]; then
        ok "https://$host works (test certificate: browsers will show a warning)"
      elif [ "$code" = "200" ] && [ "$(env_get HTTPS_MODE)" = "own-certificate" ]; then
        note "https://$host works, but this server doesn't trust its certificate. That's fine if your institution uses its own certificate authority; otherwise make sure certificate.pem includes the intermediate certificates."
      elif [ "$code" = "200" ]; then
        bad "https://$host answers, but its certificate isn't trusted yet. See: sudo ./hicsum.sh logs caddy"
      else
        bad "https://$host doesn't answer on this server. See: sudo ./hicsum.sh logs caddy"
      fi
    fi
  fi

  local free; free="$(df -Pk "$HERE" | awk 'NR==2 {print int($4/1024/1024)}')"
  if [ "${free:-0}" -ge 2 ]; then ok "${free} GB of disk space free"; else bad "Less than 2 GB of disk space free. Delete old backups or add disk."; fi
  if [ -f "$CRON_FILE" ]; then ok "Nightly jobs are scheduled ($CRON_FILE)"; else note "No nightly backup is scheduled yet. Fix: sudo ./hicsum.sh schedule-jobs"; fi
  if [ "$(env_get ABSENCE_EMAILS)" = "true" ] && [ -z "$(env_get EMAIL_HOST)" ]; then bad "ABSENCE_EMAILS is on but EMAIL_HOST is empty, so alert emails only go to the log. See docs/admin-reference.md"; fi
  if [ "$(env_get RETENTION_DAYS_AFTER_TERM)" = "0" ]; then note "RETENTION_DAYS_AFTER_TERM is 0: records are kept forever. Ask your registrar for the period (docs/security.md)"; fi
  local newest; newest="$(ls -1t "$BACKUP_DIR"/hicsum-*.tar.gz* 2>/dev/null | head -n 1 || true)"
  if [ -n "$newest" ]; then ok "Newest backup: $(basename "$newest")"; else note "No backups yet. Make one: sudo ./hicsum.sh backup"; fi
  summary
}

wait_for_app_once() {
  local code
  code="$(dc exec -T app python -c "import urllib.request
try:
    print(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/accounts/login/', headers={'Host': 'localhost', 'X-Forwarded-Proto': 'https'}), timeout=10).status)
except Exception as e:
    print(getattr(e, 'code', 0))" 2>/dev/null || true)"
  [ "$code" = "200" ]
}

summary() {
  say ""
  if [ "$PROBLEMS" -eq 0 ]; then say "Everything checked is working."; else say "$PROBLEMS problem(s) found. Each line above says how to fix it."; return 1; fi
}

# --- main ------------------------------------------------------------------

[ -n "$BACKUP_KEEP" ] || BACKUP_KEEP="$(env_get BACKUP_KEEP)"
case "$BACKUP_KEEP" in ''|*[!0-9]*) BACKUP_KEEP=14 ;; esac
[ -n "$BACKUP_PASSPHRASE_FILE" ] || BACKUP_PASSPHRASE_FILE="$(env_get BACKUP_PASSPHRASE_FILE)"

CMD="${1:-help}"
shift || true
case "$CMD" in
  help|-h|--help) usage ;;
  install-docker) cmd_install_docker "$@" ;;
  configure)      cmd_configure "$@" ;;
  start)          cmd_start ;;
  stop)           cmd_stop ;;
  restart)        cmd_restart ;;
  status)         cmd_status ;;
  logs)           cmd_logs "$@" ;;
  check)          cmd_check ;;
  create-admin)   cmd_create_admin ;;
  manage)         cmd_manage "$@" ;;
  sync-rosters)   cmd_sync_rosters "$@" ;;
  demo)           cmd_demo ;;
  backup)         cmd_backup ;;
  restore)        cmd_restore "$@" ;;
  schedule-jobs)  cmd_schedule_jobs "$@" ;;
  update)         cmd_update "$@" ;;
  uninstall)      cmd_uninstall ;;
  *) usage; die "Unknown command: $CMD" ;;
esac
