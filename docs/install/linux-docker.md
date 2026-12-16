# Install Hicsum on a Linux server with Docker

This is the **recommended** way to install Hicsum. For other choices
(Windows Server, Azure, AWS, Google Cloud, a Linux server without Docker,
other databases), see [all the ways to install](../INSTALL.md).

This guide takes you from an empty server to a working Hicsum site that
instructors can take attendance on and students can check in to. It assumes
you have **never run a Linux server before**. Every command is written out
in full, and after each one the guide says what you should see. If
something looks different, the [Troubleshooting](#part-13-troubleshooting)
part says what to do.

Plan on about **an hour and a half** of hands-on time, plus however long
your IT department takes to give you a server and a web address.

Hicsum contains nothing specific to any one institution. Your name, time
zone, sign-in service and optional features are all settings, so you never
change the code.

> **Testing status.** The project's automated tests follow this guide on a
> fresh Ubuntu 24.04 machine on every change: the helper's `configure`,
> `start`, `check`, `demo`, `backup`, `restore` and `schedule-jobs`, and
> HTTPS through Caddy with a test certificate. Those tests can't cover a
> Let's Encrypt certificate, your own certificate files, your institution
> network, firewall or mail server, or a real class, so try it on a test
> server first and report what happens on the project's GitHub page.

> **Only want a quick look?** You can try Hicsum on your own Windows or Mac
> computer in about 10 minutes, with fictional people. See
> [Try Hicsum with Docker](../try-it-docker.md).

## Contents

- [Part 0. Before you start](#part-0-before-you-start)
- [Part 1. Connect to your server](#part-1-connect-to-your-server)
- [Part 2. Prepare the server](#part-2-prepare-the-server)
- [Part 3. Download Hicsum](#part-3-download-hicsum)
- [Part 4. Install Docker](#part-4-install-docker)
- [Part 5. Answer three setup questions](#part-5-answer-three-setup-questions)
- [Part 6. Start Hicsum](#part-6-start-hicsum)
- [Part 7. Create your administrator login](#part-7-create-your-administrator-login)
- [Part 8. Set it up for your institution](#part-8-set-it-up-for-your-institution)
- [Part 9. Backups and restoring](#part-9-backups-and-restoring)
- [Part 10. Nightly backups and the nightly jobs](#part-10-nightly-backups-and-the-nightly-jobs)
- [Part 11. Updating to a new version](#part-11-updating-to-a-new-version)
- [Part 12. Go-live checklist](#part-12-go-live-checklist)
- [Part 13. Troubleshooting](#part-13-troubleshooting)
- [Part 14. Removing Hicsum](#part-14-removing-hicsum)
- [Appendix A. Common settings](#appendix-a-common-settings)
- [Appendix B. Other kinds of setup](#appendix-b-other-kinds-of-setup)
- [Appendix C. Command cheat sheet](#appendix-c-command-cheat-sheet)

---

## Part 0. Before you start

### 0.1 What you will end up with

- One Linux server running four small programs, each in its own
  "container" (a sealed box that holds a program and everything it needs):
  - **app**: Hicsum itself.
  - **db**: its PostgreSQL database, where every attendance mark is stored.
  - **jobs**: runs the nightly attendance jobs (roster files, absence alert
    emails if you turn them on, and deleting old terms once you set a
    retention period).
  - **caddy**: a web server that provides HTTPS (the padlock in the
    browser).
- One helper command, `hicsum.sh`, that does every job in this guide:
  start, stop, check, back up, restore, update.
- Encrypted nightly backups.

Hicsum stores **confidential student records** (attendance), which privacy
law protects. It never changes anything in your SIS or LMS.

### 0.2 What to ask your IT department for

Most of this guide you can do yourself. These things usually need someone in
IT. You can copy this list into an email or a ticket.

> **Request: a server for Hicsum (class attendance)**
>
> 1. **A virtual machine** running **Ubuntu Server 24.04 LTS** with 2 CPU
>    cores, 4 GB of memory and 40 GB of disk. It will hold student
>    student records (attendance), so it should sit in the network zone
>    the security office uses for confidential student data. (This size is an estimate; it
>    hasn't been measured with real class loads yet.)
> 2. **A login on that machine with sudo (administrator) rights**, that I can
>    reach with SSH from my office computer.
> 3. **Outbound internet access** from the server to download software and
>    updates: `github.com`, `download.docker.com`, `registry-1.docker.io`,
>    `production.cloudflare.docker.com`, `deb.debian.org`, `pypi.org`,
>    `files.pythonhosted.org`, `archive.ubuntu.com` and `security.ubuntu.com`
>    (and `acme-v02.api.letsencrypt.org` if we use Let's Encrypt).
> 4. **A web address** (a DNS name) such as `attendance.example.edu`,
>    pointing at the server's IP address.
> 5. **Firewall openings**: ports **80 and 443** (web) from everyone who
>    takes or checks in to attendance. Students check in from their phones,
>    often on the cellular network, so this usually means the whole
>    internet. Port **22** (SSH) from our office network only.
> 6. **An HTTPS certificate**: either permission to use a free Let's Encrypt
>    certificate (this needs ports 80 and 443 open to the internet), or a
>    certificate for the web address above as two PEM files: the certificate
>    (with its intermediate certificates) and its private key, without a
>    password.
> 7. *Only if we'll use absence alert emails:* the name and port of the
>    mail relay (SMTP), permission for this server to send through
>    it, and an approved sender address such as
>    `attendance-noreply@example.edu`.

You will also want these, which are decisions rather than IT tasks
([For decision makers](../adopting.md#offices-to-involve) has the full list
of offices):

- **Approvals.** Your institution's software, security, accessibility and
  records reviews, and whatever contract or purchasing review applies to new
  software, even free software. Start these early.
- **A retention period** for attendance records, from your registrar or
  records officer.
- **Where rosters come from.** Instructors can upload their own, which
  needs nothing from IT. Nightly files from the registrar are optional
  ([Rosters](../rosters.md)).
- **Single sign-on.** Students and instructors should sign in with their
  institutional accounts; that needs your identity team
  ([Single sign-on](../single-sign-on.md)).

### 0.3 What you need on your own computer

Only a **terminal**, the program you use to type commands to the server:

- **Windows 10 or 11**: open the **Start** menu, type `PowerShell`, and open
  **Windows PowerShell** (or **Terminal**). It already includes `ssh`.
- **Mac**: open **Finder, Applications, Utilities, Terminal**.

### 0.4 How to read this guide

- Text in a grey box like this is a command:

  ```sh
  echo hello
  ```

  Copy the whole box and paste it into the terminal, then press **Enter**.
  Run boxes one at a time, in order, and wait for each to finish (the
  prompt, ending in `$`, comes back) before the next.
- **Pasting** into a terminal: in Windows PowerShell or Terminal,
  **right-click** or press **Ctrl+V**. On a Mac, press **Cmd+V**.
- Words in CAPITALS such as `YOUR-USERNAME` are placeholders. Replace them,
  including the capitals, with your own value.
- Many commands start with **`sudo`**, which means "do this as the
  administrator". The first time, it asks for **your own password**. While
  you type it, **nothing appears on screen**, not even dots. That is normal:
  type it and press Enter.
- To **stop** a command that is running too long, press **Ctrl+C**.
- "**You should see**" tells you what a successful step looks like. Exact
  numbers, dates and version numbers will differ.

---

## Part 1. Connect to your server

IT will give you the server's name or IP address and your username. In your
terminal, type this, using your details:

```sh
ssh YOUR-USERNAME@SERVER-NAME-OR-IP
```

The first time, you see a question like *"The authenticity of host ... can't
be established. Are you sure you want to continue connecting
(yes/no/[fingerprint])?"* Type `yes` and press Enter. Then type your password
(nothing shows while you type) and press Enter.

**You should see** a welcome message and a prompt like:

```text
YOUR-USERNAME@attendance-server:~$
```

You are now typing commands **on the server**. Everything from here on
happens there, until the guide says otherwise. To disconnect later, type
`exit`.

---

## Part 2. Prepare the server

### 2.1 Install the latest updates

```sh
sudo apt update && sudo apt upgrade -y
```

This takes 1 to 10 minutes. If a purple screen asks which services to
restart, press **Enter** to accept.

**You should see** the prompt come back. If the last lines mention
`*** System restart required ***`, restart the server:

```sh
sudo reboot
```

Wait about a minute, then connect again as in [Part 1](#part-1-connect-to-your-server).

### 2.2 Install the tools the guide uses

```sh
sudo apt install -y git curl nano openssl
```

**You should see** either a list of installed packages or
`... is already the newest version`.

### 2.3 Set the server's time zone

Nightly backups run by the server's clock, so set it to your institution time
zone. Replace `America/New_York` if you are elsewhere (for example
`America/Chicago`, `America/Denver`, `America/Los_Angeles`):

```sh
sudo timedatectl set-timezone America/New_York
timedatectl
```

**You should see** a line like `Time zone: America/New_York (EST, -0500)`.

### 2.4 Turn on the server's firewall (skip if IT manages it for you)

Ask IT first: some institutions manage firewalls elsewhere and prefer you leave
this alone. If they say go ahead, run these **in this order**. The first line
keeps your SSH connection open, so don't skip it.

```sh
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable
sudo ufw status
```

**You should see** `Status: active` and the three rules (`OpenSSH`, `80/tcp`,
`443/tcp`), each listed for IPv4 and IPv6.

---

## Part 3. Download Hicsum

Hicsum goes in the folder `/opt/hicsum`:

```sh
cd /opt
sudo git clone https://github.com/mrothlis/hicsum.git
cd /opt/hicsum
ls
```

**You should see** a list of files that includes `hicsum.sh`,
`docker-compose.yml` and `docs`.

> **If it asks for a username and password**, the project's GitHub page is
> not public yet. Ask the project's owner to give your GitHub account access,
> then use your GitHub username and a
> [GitHub personal access token](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
> (not your GitHub password) when asked.

> **Every command from here on is run inside `/opt/hicsum`.** If you
> disconnect and come back later, first type:
>
> ```sh
> cd /opt/hicsum
> ```

---

## Part 4. Install Docker

Docker runs Hicsum's containers. The helper installs it from Docker's
official source:

```sh
sudo ./hicsum.sh install-docker
```

This takes about 2 minutes. **You should see**, at the end:

```text
Docker version 29.x.x, build ...
Docker Compose version v5.x.x

Docker is installed. Next: sudo ./hicsum.sh configure
```

If it stops with an error about downloading, the server can't reach the
internet; see [Troubleshooting](#the-server-cant-download-anything).

---

## Part 5. Answer three setup questions

```sh
sudo ./hicsum.sh configure
```

It asks three questions. Type your answer and press **Enter**, or just press
**Enter** to accept the suggestion shown in `[brackets]`.

### Question 1: Web address

Type the address people will use, **without** `https://`, for example
`attendance.example.edu`. It also goes into the QR code students scan, so
use the address that works on their phones.

Leave it **blank** only for a private test that you will open from the
server itself.

### Question 2: How should HTTPS work?

HTTPS gives your site the padlock. Students sign in on it, so it isn't
optional for real use. Pick one:

| Answer | Choose it when | What you need |
|---|---|---|
| `automatic` | Your site will be on the public internet. **Recommended.** | The web address is in public DNS pointing at this server, and ports 80 and 443 are open to the internet. A free certificate comes from Let's Encrypt and renews itself. |
| `own-certificate` | IT gave you certificate files, or the server is only reachable on your internal network. | Two files, copied in [step 5.1](#51-only-for-own-certificate-copy-in-your-certificate-files). |
| `test-certificate` | You want to try the server before the real certificate is ready. | Nothing. Browsers show a warning ("Your connection is not private") that you click past. **Not for real use**, and phones may refuse it. |
| `none` | Your institution puts its own web server or load balancer in front, and it handles HTTPS. | Then you are also asked whether that web server is on another computer. See [Appendix B](#b3-an-existing-web-server-or-load-balancer-in-front). |

### Question 3: Time zone

Your institution's time zone, such as `America/New_York`. Class meetings, check-in
times and the nightly jobs use it. Press Enter to accept the suggestion if
it's right.

**You should see:**

```text
Settings saved in .env

  Web address:  attendance.example.edu
  HTTPS:        automatic
  Time zone:    America/New_York

Backups will be encrypted. The passphrase is in:
  /opt/hicsum/backup-passphrase
IMPORTANT: copy that passphrase to a safe place now (your password manager or
your IT department's secrets vault). Without it, nobody can restore a backup,
for example after this server is lost. Show it with:  sudo cat /opt/hicsum/backup-passphrase

Next: sudo ./hicsum.sh start
```

This wrote your settings to a file named `.env` in `/opt/hicsum`. It holds a
secret key and a database password that were made up for you at random, and
every optional setting (all switched off), each with a short explanation.
Keep this file private, and don't change the secret key or the database
password.

It also made a **backup passphrase** in the file
`/opt/hicsum/backup-passphrase`, so the backups in Part 9 are encrypted. Do
this now, before going on:

1. Show the passphrase: `sudo cat /opt/hicsum/backup-passphrase`
2. Copy the line it prints into your institution's password manager (or
   wherever your IT department keeps secrets), labelled "Hicsum backup
   passphrase". It must be stored **off this server**: if the server is
   lost, the backups can only be opened with this passphrase.

You can run `configure` again at any time to change your answers: it
suggests your current answers in `[brackets]`, keeps the secret key, the
password and every other setting, and saves a copy of the old file first.
The settings are explained in [Appendix A](#appendix-a-common-settings).

### 5.1 Only for `own-certificate`: copy in your certificate files

Hicsum needs two files in **PEM** format (text files that begin with
`-----BEGIN`):

| Put this | At this exact path on the server |
|---|---|
| The certificate, followed by any intermediate (chain) certificates | `/opt/hicsum/data/certs/certificate.pem` |
| The private key, without a password | `/opt/hicsum/data/certs/private-key.pem` |

The simplest way is to paste them. Open each certificate file on your own
computer in Notepad (Windows) or TextEdit (Mac) and copy all of its text.
Then on the server:

```sh
sudo nano /opt/hicsum/data/certs/certificate.pem
```

Paste (right-click, or Cmd+V), then save and close: press **Ctrl+O**,
**Enter**, then **Ctrl+X**. If IT gave you the chain as a separate file,
paste it into the same file, directly below the certificate. Do the same for
the key:

```sh
sudo nano /opt/hicsum/data/certs/private-key.pem
```

Then protect the key so only the administrator can read it:

```sh
sudo chmod 600 /opt/hicsum/data/certs/private-key.pem
```

> **If IT gave you a `.pfx` or `.p12` file** instead, convert it on the
> server. First copy it there from your own computer (run this on **your
> computer**, not the server):
>
> ```sh
> scp PATH-TO/certificate.pfx YOUR-USERNAME@SERVER-NAME-OR-IP:~/
> ```
>
> Then, back on the server (it asks for the `.pfx` password each time):
>
> ```sh
> cd /opt/hicsum
> sudo openssl pkcs12 -in ~/certificate.pfx -nokeys -out data/certs/certificate.pem
> sudo openssl pkcs12 -in ~/certificate.pfx -nocerts -nodes -out data/certs/private-key.pem
> sudo chmod 600 data/certs/private-key.pem
> rm ~/certificate.pfx
> ```

---

## Part 6. Start Hicsum

```sh
sudo ./hicsum.sh start
```

The first start downloads and builds everything, which takes **3 to 10
minutes**. Later starts take seconds. **You should see**, at the end:

```text
Hicsum is running at https://attendance.example.edu
```

Now check that every part is healthy:

```sh
sudo ./hicsum.sh check
```

**You should see** a list of `OK` lines. `NOTE` lines are reminders, not
errors. At this stage it is normal to see `PROBLEM` for **no administrator**
(you fix it in Part 7) and `NOTE` lines for terms, retention and backups.
Any other `PROBLEM` line says how to fix it.

Open the web address in your browser. **You should see** the Hicsum sign-in
page.

> With `test-certificate`, the browser first warns that the connection is not
> private. Choose **Advanced**, then **Continue** (or **Proceed**). This is
> expected only for the test certificate.

Hicsum now starts by itself whenever the server restarts.

---

## Part 7. Create your administrator login

### 7.1 Create the login

```sh
sudo ./hicsum.sh create-admin
```

It asks for a **username** (for example your institutional username), an
**email** (press Enter to skip) and a **password** twice. Nothing shows
while you type the password. Use a long one: this login can see every
student's attendance.

**You should see** `Superuser created successfully.`

### 7.2 Sign in

Open your web address, sign in with that username and password, and choose
**Admin** at the top right. That's where you add terms and sections by
hand, and see the audit trail.

Run the check again: `sudo ./hicsum.sh check`. The administrator `PROBLEM`
is gone.

### 7.3 Try it with fictional data (test servers only)

On a **test** server you can load fictional sections, students and
attendance, with sample logins, to see every feature:

```sh
sudo ./hicsum.sh demo
```

Type `yes`. It prints the sample logins (`demo.instructor`, `demo.ta`,
`demo.student`, `demo.admin`) and their password. **Never do this on the
real server**: it adds fictional people to your records.

---

## Part 8. Set it up for your institution

Hicsum now runs. The rest of the setup is the same on every kind of
install, so it has its own guide:
**[Set up Hicsum for your institution](set-up.md)**. It covers your
institution's name, terms and sections, rosters, single sign-on, absence
alert emails, the retention period, and the go-live checklist.

On this install:

- Wherever that guide says `python manage.py`, type
  `sudo ./hicsum.sh manage`. For example
  `sudo ./hicsum.sh manage sync_rosters --dir /data/rosters`.
- To change a setting, edit `.env` and restart
  ([Appendix A](#appendix-a-common-settings)).
- **Roster files from the registrar** go in `/opt/hicsum/data/rosters` on
  the server, which the app sees as `/data/rosters`. Set
  `ROSTER_CSV_DIR=/data/rosters` in `.env`, restart, and try them now with
  `sudo ./hicsum.sh sync-rosters`.

---

## Part 9. Backups and restoring

### 9.1 Make a backup now

```sh
sudo ./hicsum.sh backup
```

**You should see** `Backup saved: /opt/hicsum/backups/hicsum-DATE.tar.gz.enc`.

One backup file holds everything: the database (every section, roster,
attendance mark and the audit trail), a copy of your `.env` settings file,
and the `data` folder (certificates and roster files). The newest 14 are
kept; older ones are deleted automatically. Because backups hold passwords
and student records, only the administrator can open the folder.

### 9.2 Encrypt your backups

New installs already do this: `configure` made the passphrase file and added
a `BACKUP_PASSPHRASE_FILE=` line to `.env`, and backup names end in
`.tar.gz.enc` (AES-256). Just make sure the passphrase is saved off the
server ([Part 5](#part-5-answer-three-setup-questions)).

If `backup` prints a large **WARNING: this backup is NOT encrypted** (for
example on a server set up by hand), do this once:

1. Make a passphrase file that only the administrator can read:

   ```sh
   sudo sh -c 'openssl rand -base64 48 > /opt/hicsum/backup-passphrase && chmod 600 /opt/hicsum/backup-passphrase'
   ```

2. Show it and **save it somewhere safe off this server**, such as your
   institution's password manager. Without it, encrypted backups can never
   be restored.

   ```sh
   sudo cat /opt/hicsum/backup-passphrase
   ```

3. Tell the helper to use it, by adding this line to `/opt/hicsum/.env`:

   ```
   BACKUP_PASSPHRASE_FILE=/opt/hicsum/backup-passphrase
   ```

4. Make a backup: `sudo ./hicsum.sh backup`. **You should see** a file name
   ending in `.tar.gz.enc`.

### 9.3 Keep a copy somewhere else

A backup on the same server is lost if the server is. Do at least one:

- **Best: let Hicsum copy every backup somewhere else by itself.** Add one
  line to `/opt/hicsum/.env` naming a second place — a folder where IT has
  mounted a network share, or an [rclone](https://rclone.org) remote
  (`sudo apt install rclone`, then `sudo rclone config`):

  ```
  BACKUP_OFFSITE_DEST=/mnt/backup-share
  ```

  From then on every backup is copied there as it is made, the same number
  are kept there as locally, and `sudo ./hicsum.sh check` warns when the
  copies stop working. The destination must be storage your institution
  allows for confidential student records.
- **Or** ask IT to include `/opt/hicsum/backups/` in the server's regular
  backups, stored where your institution allows student records.
- **Or** copy one off by hand. On the server:

  ```sh
  sudo cp /opt/hicsum/backups/hicsum-DATE.tar.gz.enc ~/
  sudo chown $USER ~/hicsum-DATE.tar.gz.enc
  ```

  Then on **your computer**:

  ```sh
  scp YOUR-USERNAME@SERVER-NAME-OR-IP:~/hicsum-DATE.tar.gz.enc .
  ```

  Store it somewhere your institution approves for confidential student
  data, then delete the copy in your home folder on the server
  (`rm ~/hicsum-DATE.tar.gz.enc`).

Backups are copies of student records too: keep them no longer than your
retention period.

### 9.4 Restore a backup

This **replaces** everything currently in Hicsum with the backup. It first
makes a safety backup of the current data, just in case.

```sh
sudo ./hicsum.sh restore
```

With no file named, it lists the backups on the server. Then:

```sh
sudo ./hicsum.sh restore backups/hicsum-DATE.tar.gz.enc
```

Type `yes` when asked. **You should see** `Database restored.`,
`Starting Hicsum...` and then `Hicsum is running at ...`.

That puts back the database only. To also put back the `data` folder
(certificates and roster files) and see the settings saved with the backup,
add `--with-files`:

```sh
sudo ./hicsum.sh restore backups/hicsum-DATE.tar.gz.enc --with-files
```

The files from the backup replace the ones in `data` with the same names.
Your current `.env` is never overwritten: the settings from the backup go
into a new file, `.env.from-backup`, next to it. Compare the two:

```sh
sudo diff .env .env.from-backup
```

Lines starting with `<` are in your current settings, lines starting with
`>` are in the backup. Copy over any line you need with `sudo nano .env`,
then run `sudo ./hicsum.sh restart`. Delete `.env.from-backup` when you are
done (`sudo rm .env.from-backup`): it holds passwords.

Each backup records which Hicsum version made it. If that is not the
version this server runs, the restore says so before it starts. A backup
from an older version is fine: Hicsum updates the database when it starts.
For a backup from a newer version, the message gives the command that
switches this server to that version first.

**Test a restore** once before you go live, so you know it works and how
long it takes.

### 9.5 Move to a new server (or recover from a lost one)

1. On the new server, follow Parts 1 to 6. Use the same web address.
2. Copy your backup file to the new server's `/opt/hicsum/backups/` folder
   (`sudo mkdir -p /opt/hicsum/backups` first). Put the passphrase you saved
   into `/opt/hicsum/backup-passphrase` (`sudo nano`, then
   `sudo chmod 600 /opt/hicsum/backup-passphrase`), and check `.env` has the
   `BACKUP_PASSPHRASE_FILE=` line.
3. Restore the database and the data folder:

   ```sh
   sudo ./hicsum.sh restore backups/hicsum-DATE.tar.gz.enc --with-files
   ```

4. Compare the old settings with the new ones, as in 9.4
   (`sudo diff .env .env.from-backup`). Copy `DJANGO_SECRET_KEY` and any
   sign-in (SSO), mail, roster and retention lines from the old settings
   into `.env`, then run `sudo ./hicsum.sh restart`. Keep the new server's
   `DATABASE_URL` and `POSTGRES_PASSWORD`.

A planned move (old server still running, DNS switch, how to back out) has
its own step-by-step runbook:
[Moving Hicsum to a new server](server-move.md). The runbook runs in the
project's CI on every change to the install script, so it is known to work.

### 9.6 Prove a backup restores

A backup only counts once a restore of it has worked. This loads the newest
backup into a scratch database, counts what came back, and throws the
scratch database away — the real one is not touched:

```sh
sudo ./hicsum.sh verify-backup
```

**You should see** `OK: the backup restores cleanly (...)`. Part 10's
schedule runs this on the 1st of every month, and `sudo ./hicsum.sh check`
warns when a month's test failed or stopped happening. Once a year, do the
real thing instead: restore onto a scratch server, following the
[server-move runbook](server-move.md) — that also proves the *people* and
the passphrase can do it, not just the script.

---

## Part 10. Nightly backups and the nightly jobs

Two kinds of nightly work:

- **The attendance jobs** run inside Hicsum's `jobs` container at
  `NIGHTLY_AT` (2:30 AM in `TIME_ZONE` unless you change it). Nothing to set
  up. Each does something only when it applies: read the registrar's roster
  files (if `ROSTER_CSV_DIR` is set), send absence alert emails that are due
  (if turned on), delete "one check-in per phone" records from finished
  check-ins, and delete terms past `RETENTION_DAYS_AFTER_TERM` (if it isn't
  `0`). See what they did with `sudo ./hicsum.sh logs jobs`.
- **Backups** run from the server's own scheduler. Turn them on:

  ```sh
  sudo ./hicsum.sh schedule-jobs
  ```

  **You should see** that a backup will run every night at 1:30 AM (server
  time), keeping the newest 14, that the newest backup is test-restored
  into a scratch database on the 1st of every month (9.6), that the site's
  health is checked every hour (problems are emailed to administrators), and
  that fix releases are installed automatically every Sunday at 3:30 AM
  (Part 11). What each run did goes to `/var/log/hicsum.log`.

---

## Part 11. Updating to a new version

1. Read what changed in the new version on the project's GitHub page
   (**Releases**, or the `CHANGELOG.md` file).
2. Pick a time with no classes: the site is unavailable for about a minute.
3. Run:

   ```sh
   cd /opt/hicsum
   sudo ./hicsum.sh update
   ```

It makes a backup, downloads the newest **released** version (the newest
version tag, such as `v1.2.0`), rebuilds, applies any database changes,
restarts and checks the site really works (the smoke test). **You should
see** `Updated from v1.1.0 to v1.2.0 ... every check passed`. If the new
version fails its checks, the update **undoes itself**: the old version and
the backup made moments before are put back, and nothing is lost. Finish
with `sudo ./hicsum.sh check`.

### Automatic updates

`sudo ./hicsum.sh schedule-jobs` (Part 10) also schedules
`sudo ./hicsum.sh update --auto` every Sunday at 3:30 AM. It installs what
`AUTO_UPDATES` in `.env` allows — `fixes` (fix releases of the version you
run, the default), `all` (also feature releases once they have been out
`AUTO_UPDATE_WAIT_DAYS` days), or `off` — with the same
backup-first-and-undo-itself safety, and emails administrators when it
installed, held back or rolled back an update. A new major version, or a
release whose notes have "Upgrading" steps to do by hand, is never installed
automatically.

If no version has been released yet, it says so and follows the newest code
on the main branch instead.

To install one particular version, name it:

```sh
sudo ./hicsum.sh update --to v1.2.0
```

Keep the server itself updated too, monthly:
`sudo apt update && sudo apt upgrade -y`.

### Undo an update

If you find a problem after an update that passed its checks, one command
puts back both the old version and the backup the update made just before
it (the new version may have changed the database, so going back needs
both):

```sh
cd /opt/hicsum
sudo ./hicsum.sh rollback
```

It says exactly what it will undo, makes a safety backup of the current
data first, and finishes with the smoke test. Check that it works
(`sudo ./hicsum.sh check`), then tell whoever looks after Hicsum what went
wrong. The next `update` takes you to the newest version again.

---

## Part 12. Go-live checklist

Use the full checklist in
[Set up Hicsum for your institution](set-up.md#go-live-checklist). On this
install, also:

- [ ] `sudo ./hicsum.sh check` shows no `PROBLEM` lines.
- [ ] The site opens at its real address with a padlock and **no**
      certificate warning (not `test-certificate`), on a computer and on a
      phone using cellular data.
- [ ] `sudo ./hicsum.sh schedule-jobs` was run, backups are copied off the
      server, and a restore was tested (Part 9.4).
- [ ] The backup passphrase is saved off the server.
- [ ] The **Site check** page (signed in as an administrator) shows nothing
      red, and `ALERT_EMAILS` is set so the hourly health check can reach
      someone.
- [ ] `sudo ./hicsum.sh demo` was **not** run on this server (or the server
      was rebuilt since).

---

## Part 13. Troubleshooting

**First, always run the check.** Most problems are named there, with the
fix:

```sh
cd /opt/hicsum
sudo ./hicsum.sh check
```

To see what a part of Hicsum has been saying (its log), use one of:

```sh
sudo ./hicsum.sh logs app
sudo ./hicsum.sh logs jobs
sudo ./hicsum.sh logs caddy
sudo ./hicsum.sh logs db
```

### Running commands

**`sudo: ./hicsum.sh: command not found`** or **`No such file or
directory`**: you're not in the Hicsum folder. Run `cd /opt/hicsum` and try
again.

**`Permission denied`** when running `./hicsum.sh`: run
`sudo chmod +x /opt/hicsum/hicsum.sh`, then try again.

**"This command needs administrator rights"**: type `sudo ` in front of the
command.

**`Could not get lock /var/lib/dpkg/lock-frontend`**: the server is
installing its own updates in the background. Wait 5 minutes and try again.

**`git clone` asks for a username and password**: see the note in
[Part 3](#part-3-download-hicsum).

### The server can't download anything

`install-docker`, `start` or `update` stops with errors such as `Could not
resolve host`, `Connection timed out`, or `failed to solve ... pip install`:
the server can't reach the internet. Send IT the list of addresses in
[Part 0.2](#02-what-to-ask-your-it-department-for), item 3.

If your institution requires an **outbound web proxy**, give it to Docker. Replace
`PROXY-ADDRESS:PORT` with what IT tells you:

```sh
sudo mkdir -p /etc/systemd/system/docker.service.d
printf '[Service]\nEnvironment="HTTP_PROXY=http://PROXY-ADDRESS:PORT" "HTTPS_PROXY=http://PROXY-ADDRESS:PORT" "NO_PROXY=localhost,127.0.0.1"\n' | sudo tee /etc/systemd/system/docker.service.d/proxy.conf
sudo systemctl daemon-reload
sudo systemctl restart docker
```

### The site won't open in a browser

**"This site can't be reached" or it loads forever**:

1. Run `sudo ./hicsum.sh check`. If everything is `OK`, Hicsum is fine and
   the problem is between your browser and the server.
2. Check that the web address points at this server. On your computer, run
   `nslookup attendance.example.edu` (your address); the IP address it shows
   must be the server's. If not, ask IT to fix the DNS record.
3. Ask IT whether ports 80 and 443 are open to you, both on the institution
   firewall and, if you did Part 2.4, with `sudo ufw status`.

**It works on the internal network but not on students' phones**: ports 80 and 443 are
open only to the institution's network, or the address is only in your DNS. Ask
IT to open them to the internet (students often check in over cellular
data).

**"Bad Request (400)"**: the address you typed isn't the one in the
settings. Run `sudo ./hicsum.sh configure`, give the address people actually
use, then `sudo ./hicsum.sh restart`. To allow a second address, see
`DJANGO_ALLOWED_HOSTS` in [Appendix A](#appendix-a-common-settings).

**"CSRF verification failed" when you sign in or save**: the same cause as
above (the address doesn't match the settings), or you opened the site with
`http://` and HTTPS is set to `none` without a proxy in front. Re-run
`configure` with the right address and HTTPS choice, then `restart`.

**"Your connection is not private" / certificate warnings**:

- With `test-certificate` this is expected.
- With `automatic`, run `sudo ./hicsum.sh logs caddy` and look for
  `challenge failed` or `could not get certificate`. Let's Encrypt must
  reach your server from the internet on ports 80 and 443 at your web
  address. If your server is on the internal network only, it can't; ask IT for a
  certificate and switch to `own-certificate` (run `configure` again).
  Let's Encrypt also limits how many attempts you get per week, so fix the
  cause before restarting many times.
- With `own-certificate`, check that `certificate.pem` contains the
  intermediate certificates too, and that the certificate is for exactly
  the web address you configured.

**The caddy log says `address already in use`**: another web server
(often Apache or nginx) is already using port 80 or 443. See which:

```sh
sudo ss -ltnp | grep -E ':(80|443) '
```

If it's one you don't need, turn it off (`apache2` or `nginx`):

```sh
sudo systemctl disable --now apache2
sudo ./hicsum.sh restart
```

If you do need it, choose HTTPS `none` and have that web server pass
requests to Hicsum ([Appendix B](#b3-an-existing-web-server-or-load-balancer-in-front)).

### Hicsum won't start

**`start` says "Hicsum did not answer within 3 minutes"**: it prints the
last log lines. Look for:

- `DJANGO_SECRET_KEY` errors: run `sudo ./hicsum.sh configure` (it makes a
  proper key), then `start`.
- `password authentication failed for user "hicsum"`: the database password
  in `.env` was changed after the database was created. Put the old `.env`
  back: `configure` saved copies named `.env.backup-DATE`. List them with
  `ls -a /opt/hicsum`, then
  `sudo cp /opt/hicsum/.env.backup-DATE /opt/hicsum/.env` and
  `sudo ./hicsum.sh restart`.
- `No space left on device`: see [The disk is full](#the-disk-is-full).

**After the server restarted, the site is down**: Docker should start by
itself. Check with `sudo systemctl is-enabled docker` (should say
`enabled`); if not, run `sudo systemctl enable --now docker`, then
`sudo ./hicsum.sh start`.

### Signing in and check-in

**Forgot the administrator password**: set a new one (replace the
username):

```sh
sudo ./hicsum.sh manage changepassword YOUR-ADMIN-USERNAME
```

**"Too many failed sign-in attempts"**: wait 15 minutes (`LOGIN_LOCKOUT_MINUTES`),
or reset the password as above.

**The QR code on the projector opens the wrong address**: set
`HICSUM_SITE_URL` in `.env` to the `https://` address students use, then
`sudo ./hicsum.sh restart`.

**Students see "We couldn't find you on a class roster"**: their sign-in
account isn't linked to a roster entry. With single sign-on, check their
roster email matches the email the identity provider sends, or set
`SSO_ATTR_STUDENT_ID` ([Single sign-on](../single-sign-on.md)).

Single sign-on problems are covered in
[Single sign-on](../single-sign-on.md#troubleshooting).

### The disk is full

```sh
df -h /
sudo du -sh /opt/hicsum/backups
```

Delete old backups you have copied elsewhere
(`sudo rm /opt/hicsum/backups/hicsum-OLD-DATE.tar.gz.enc`), lower
`BACKUP_KEEP` in `.env`, or ask IT for a bigger disk. Old Docker images can
also be removed: `sudo docker image prune -f`.

### Getting help

See [SUPPORT.md](https://github.com/mrothlis/hicsum/blob/main/SUPPORT.md).
When you ask, run:

```sh
sudo ./hicsum.sh support-bundle
```

It collects the logs, versions, container state and health results — with
every secret replaced by `[hidden]` — into one file to attach. Open it and
look first: logs can still mention people's names. **Never** post `.env`,
the backup passphrase, or anything with student names in it.

---

## Part 14. Removing Hicsum

Before removing it, keep a final backup if your retention schedule
requires the records.

```sh
cd /opt/hicsum
sudo ./hicsum.sh uninstall
```

Type `DELETE` (in capitals) when asked. It deletes Hicsum's containers,
database and certificates, and the nightly backup schedule. Then it tells you
how to delete the backups and the folder.

---

## Appendix A. Common settings

These are the settings most institutions change. **Every** setting is in the
[administration reference](../admin-reference.md#settings), and
`.env.example` lists each one with a short note.

Settings live in `/opt/hicsum/.env`. To change one:

```sh
sudo nano /opt/hicsum/.env
```

Change the value after the `=` (no spaces around it), save with **Ctrl+O**,
**Enter**, **Ctrl+X**, then apply it:

```sh
sudo ./hicsum.sh restart
```

A line that starts with `#` is a note and is ignored. To add a setting that
isn't in the file, add a new line `NAME=value`.

### Web address and HTTPS (written by `configure`)

| Setting | What it means |
|---|---|
| `SITE_ADDRESS` | The web address, such as `attendance.example.edu`, or `localhost` for a test on the server. |
| `DJANGO_ALLOWED_HOSTS` | Every address the site answers to, separated by commas. To accept a second name, add it here and to the next line too. Keep `localhost,127.0.0.1` at the end: the check uses them. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | The same addresses with `https://` in front, separated by commas. Forms are only accepted from these. |
| `HICSUM_SITE_URL` | The address in the check-in QR code and on the projector, with `https://`. |
| `DJANGO_BEHIND_HTTPS_PROXY` | `true` when HTTPS is handled in front of the app (Caddy or your own web server). Makes sign-in cookies HTTPS-only. |
| `DJANGO_SSL_REDIRECT` | `true` sends anyone who uses `http://` to `https://`. |
| `DJANGO_HSTS_SECONDS` | Not set at first. Tells browsers to always use HTTPS for this many seconds. Add it only when HTTPS works fully: start with `3600`, later `31536000`. |
| `COMPOSE_PROFILES` | `https` runs the Caddy HTTPS container; empty means no Caddy. |
| `HTTPS_MODE` | Which Caddy setup to use: `automatic`, `own-certificate` or `test-certificate`. |
| `APP_PORT` | Where the app itself listens on the server. `127.0.0.1:8000` (only this server; normal). `0.0.0.0:8000` lets another computer's web server reach it ([Appendix B](#b3-an-existing-web-server-or-load-balancer-in-front)). |

### Security (written by `configure`; don't change)

| Setting | What it means |
|---|---|
| `DJANGO_SECRET_KEY` | A random secret that protects sign-ins and check-in codes. Never share it. Changing it signs everyone out. Hicsum refuses to start if it's missing, short, or the example value. |
| `DJANGO_DEBUG` | Always `false` on a server. `true` shows internal details to visitors. |
| `POSTGRES_PASSWORD` | The database password. Set once when the database is first created; **changing it later breaks the connection**. |
| `DATABASE_URL` | How the app finds the database. Contains the same password. To use a database run by IT instead, see [Appendix B](#b1-a-database-run-by-your-it-department). |
| `BACKUP_PASSPHRASE_FILE` | The file with the passphrase that encrypts backups ([Part 9.2](#92-encrypt-your-backups)). |

### Institution and records

| Setting | Default | What it means |
|---|---|---|
| `TIME_ZONE` | `America/New_York` | Local time zone. Class times, check-in and the nightly jobs use it. |
| `HICSUM_INSTITUTION_NAME` | empty | Your institution's name, shown in the page header and on printed reports. |
| `HICSUM_SITE_NAME` | `Hicsum` | The site's name in the header. Many institutions use `Class Attendance`. |
| `RETENTION_DAYS_AFTER_TERM` | `0` (keep everything) | Days to keep each term's records after it ends; the nightly job then deletes them. From your records retention schedule. |
| `STUDENT_SELF_VIEW` | `true` | Students can see their own record (each instructor can still turn it off). |
| `ROSTER_CSV_DIR` | empty | Set to `/data/rosters` to read the registrar's nightly files from `/opt/hicsum/data/rosters` ([Rosters](../rosters.md)). |
| `NIGHTLY_AT` | `02:30` | When the jobs container runs the nightly attendance jobs, 24-hour time. |

### Optional features (all off until you turn them on)

| Setting | What it means |
|---|---|
| `CHECKIN_LOCATION_ALLOWED` | `true` lets instructors turn on the location check at check-in. Ask your security office first ([Security](../security.md#check-in-safeguards-optional)). |
| `ABSENCE_EMAILS` | `true` lets instructors turn on absence alert emails. Needs the `EMAIL_*` settings. |
| `ABSENCE_EMAILS_TO_ADVISORS` | `true` also lets instructors include the student's advisor. Ask your registrar first. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Your institution mail relay and approved sender. Without `EMAIL_HOST`, emails go to the log instead. |
| `SSO_PROTOCOL` and the other `SSO_*` settings, `LOCAL_LOGIN` | Single sign-on ([Single sign-on](../single-sign-on.md#every-sso-setting)). |
| `BACKUP_KEEP` | How many backups `hicsum.sh backup` keeps (default 14). |

---

## Appendix B. Other kinds of setup

The main guide is the path the project tests. These variations are for IT
staff who already run these things.

### B.1 A database run by your IT department

Hicsum works with PostgreSQL (14 or newer), Microsoft SQL Server (and Azure
SQL) and MySQL or MariaDB. Ask for an empty database and a login that owns
it, then follow [Databases](databases.md) to set `DATABASE_URL` (and, for
SQL Server or MySQL, `DATABASE_DRIVERS`) in `.env`, and
`sudo ./hicsum.sh restart`. The bundled `db` container still runs but is no
longer used. Backups: use your IT department's database backups;
`hicsum.sh backup` and `restore` only include the bundled database.

### B.2 Windows Server, the cloud, or Linux without Docker

Each has its own guide; see [all the ways to install](../INSTALL.md).

### B.3 An existing web server or load balancer in front

If HTTPS is handled by your own nginx, Apache, IIS, F5 or cloud load
balancer, run `configure` with HTTPS `none`:

- If that web server is **on the same server**, answer `no` to "another
  computer". Point it at `http://127.0.0.1:8000`.
- If it is **on another computer**, answer `yes`. The app then listens on
  port 8000 of this server; point the web server at
  `http://THIS-SERVER:8000`.

Either way it must send the original `Host` header and
`X-Forwarded-Proto: https`. An nginx example is in the
[administration reference](../admin-reference.md#your-own-https-proxy).

> Docker publishes ports itself, so a `ufw` rule doesn't limit a port that
> Docker opens to everyone. With `APP_PORT=0.0.0.0:8000`, use the network
> firewall (ask IT) or a cloud security group to limit port 8000 to the web
> server.

### B.4 Kubernetes and other container platforms

Build the image from the `Dockerfile` and pass the settings as environment
variables. See
[your own container platform](../admin-reference.md#your-own-container-platform).

---

## Appendix C. Command cheat sheet

Run all of these from `/opt/hicsum` (type `cd /opt/hicsum` first).

| To | Run |
|---|---|
| See every command | `sudo ./hicsum.sh help` |
| Check everything | `sudo ./hicsum.sh check` |
| Start / stop / restart | `sudo ./hicsum.sh start` / `stop` / `restart` |
| See whether each part is running | `sudo ./hicsum.sh status` |
| See recent log lines | `sudo ./hicsum.sh logs app` (or `jobs`, `caddy`, `db`) |
| Change setup answers | `sudo ./hicsum.sh configure` |
| Add an administrator | `sudo ./hicsum.sh create-admin` |
| Reset a password | `sudo ./hicsum.sh manage changepassword USERNAME` |
| Read the registrar's roster files now | `sudo ./hicsum.sh sync-rosters` |
| See which absence alerts would go out | `sudo ./hicsum.sh manage send_absence_alerts --dry-run` |
| See which terms the retention purge would delete | `sudo ./hicsum.sh manage purge_expired_terms --dry-run` |
| Back up now | `sudo ./hicsum.sh backup` |
| Restore | `sudo ./hicsum.sh restore backups/FILE.tar.gz.enc` |
| Nightly backups | `sudo ./hicsum.sh schedule-jobs` |
| Update | `sudo ./hicsum.sh update` |
| Undo the last update | `sudo ./hicsum.sh rollback` |
| Load fictional demo data (tests only) | `sudo ./hicsum.sh demo` |
| Remove | `sudo ./hicsum.sh uninstall` |
