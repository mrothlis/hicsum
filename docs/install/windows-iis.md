# Install Hicsum on Windows Server with IIS

Use this guide if your IT department runs Windows Server and IIS. Hicsum
runs as a normal IIS website: IIS handles HTTPS and starts Hicsum (Python
with the waitress web server) through Microsoft's **HttpPlatformHandler**
module. One PowerShell script does the install and later updates, and it
also schedules the nightly attendance jobs.

> **Testing status.** The project's automated tests follow this guide on
> fresh **Windows Server 2022 and 2025** machines whenever the Windows files
> change, every week, and on demand: steps 2 to 4 (IIS, HttpPlatformHandler,
> Python from python.org, the installer, with SQL Server Express and with
> SQLite), the checks in step 6, the nightly task in step 7, an update
> (step 9) and removal (step 11). All of those steps pass. Those tests can't cover the HTTPS
> certificate and binding (step 5), URL Rewrite, a real mail server, or your
> own network and database server, so try it on a test server first and
> report what happens on the project's GitHub page.

Works on **Windows Server 2019, 2022 or 2025**. The usual database is
Microsoft SQL Server; PostgreSQL and MySQL for Windows also work
([Databases](databases.md)).

## Contents

- [1. What to ask IT for](#1-what-to-ask-it-for)
- [2. Prepare the server](#2-prepare-the-server)
- [3. Download Hicsum](#3-download-hicsum)
- [4. Run the installer](#4-run-the-installer)
- [5. Turn on HTTPS](#5-turn-on-https)
- [6. Create your administrator and set it up](#6-create-your-administrator-and-set-it-up)
- [7. The nightly jobs](#7-the-nightly-jobs)
- [8. Backups](#8-backups)
- [8a. Security settings for this server](#8a-security-settings-for-this-server)
- [8b. Absence alert emails (optional)](#8b-absence-alert-emails-optional)
- [9. Updating](#9-updating)
- [10. Troubleshooting](#10-troubleshooting)
- [11. Removing it](#11-removing-it)

## 1. What to ask IT for

> **Request: a server for Hicsum (class attendance)**
>
> 1. A **Windows Server 2022** (or 2019/2025) virtual machine with 2 CPU
>    cores, 4 GB of memory and 40 GB of disk, and an administrator login I
>    can use over Remote Desktop. It will hold confidential student records
>    (attendance), so it should sit in the network zone your security
>    office uses for confidential student data.
> 2. An **empty SQL Server database** named `hicsum` and a SQL login that
>    owns it (see [Databases](databases.md#what-to-ask-your-database-team-for)).
> 3. **Outbound internet access** from the server to `python.org`,
>    `pypi.org`, `files.pythonhosted.org`, `github.com` and
>    `download.microsoft.com`, to install and update the software.
> 4. A **web address** such as `attendance.example.edu` pointing at the
>    server, with ports **80 and 443** open to students and staff (on and
>    off the internal network, since students check in from their phones, often on the
>    cellular network).
> 5. An **HTTPS certificate** for that address, installed in the server's
>    certificate store (or as a `.pfx` file with its password).
> 6. *Only if you'll use absence alert emails:* the institution's mail relay's
>    name and port (SMTP), permission for this server to send through it,
>    and an approved sender address such as `attendance-noreply@example.edu`.

Plus your institution's software, security, accessibility and contract
reviews ([For decision makers](../adopting.md#offices-to-involve)).

## 2. Prepare the server

Connect with **Remote Desktop**. Every command below goes in **PowerShell
as administrator**: open **Start**, type `PowerShell`, right-click **Windows
PowerShell** and choose **Run as administrator**. Paste a command with
right-click, then press **Enter**.

### 2.1 Turn on IIS

```powershell
Install-WindowsFeature -Name Web-Server -IncludeManagementTools
```

**You should see** `Success: True`. (If it says a restart is needed, restart,
then open PowerShell as administrator again.)

### 2.2 Install HttpPlatformHandler

Microsoft's **HttpPlatformHandler v1.2** (64-bit) lets IIS start Python.
Download and install it with these two commands (the link is Microsoft's own
permanent link to `httpPlatformHandler_amd64.msi`):

```powershell
Invoke-WebRequest -UseBasicParsing 'https://go.microsoft.com/fwlink/?LinkId=690721' -OutFile "$env:TEMP\httpPlatformHandler.msi"
Start-Process msiexec.exe -Wait -ArgumentList '/i', "$env:TEMP\httpPlatformHandler.msi", '/quiet', '/norestart'
```

(Or download it from
[Microsoft's HttpPlatformHandler page](https://www.iis.net/downloads/microsoft/httpplatformhandler)
and run it with the suggested options.) Then check:

```powershell
Import-Module WebAdministration
Get-WebGlobalModule | Where-Object Name -eq 'httpPlatformHandler'
```

**You should see** one line naming `httpPlatformHandler`.

### 2.3 Install Python

Use **Python 3.14** (3.10 or newer works; the project's Windows tests use
3.14 and 3.15). Go to
[python.org's Windows downloads](https://www.python.org/downloads/windows/),
find the newest **Python 3.14** release, and download its **Windows
installer (64-bit)**, a file named like `python-3.14.2-amd64.exe`. (The page
also offers the new "Python install manager"; you don't need it for a
server.)

In the installer, tick **Add python.exe to PATH**, choose **Customize
installation**, keep the defaults on the next page, then on **Advanced
Options** tick **Install Python 3.14 for all users** and **Install**.
Installing for all users matters: the website runs as its own account,
which can't use a Python installed only for you.

Close PowerShell, open it again as administrator, and check:

```powershell
py -3 --version
```

**You should see** `Python 3.14.x`. If it shows a different version because
the server has several, the installer uses that one; that's fine if it's
3.10 or newer.

### 2.4 Install Git (optional)

Git makes updating one command. Install it from
[Git for Windows](https://git-scm.com/download/win) with the suggested
options, then close and reopen PowerShell. Without Git, you can download
Hicsum as a ZIP file instead (step 3).

## 3. Download Hicsum

With Git:

```powershell
cd C:\
git clone https://github.com/mrothlis/hicsum.git C:\Hicsum
cd C:\Hicsum
```

Without Git: on the project's GitHub page choose **Code**, then **Download
ZIP**, and unzip it so that the files are in `C:\Hicsum` (you should have
`C:\Hicsum\manage.py`, not `C:\Hicsum\hicsum-main\manage.py`). Then:

```powershell
cd C:\Hicsum
Get-ChildItem -Recurse | Unblock-File
```

## 4. Run the installer

```powershell
cd C:\Hicsum
powershell -ExecutionPolicy Bypass -File .\deploy\windows\install.ps1
```

It asks three questions:

1. **Web address**, such as `attendance.example.edu`.
2. **Database address**, for SQL Server written like
   `mssql://LOGIN:PASSWORD@SQLSERVER-NAME:1433/hicsum`
   (see [Databases](databases.md) for symbols in passwords and encryption
   options).
3. **Time zone**, such as `America/New_York`.

It then creates a Python environment in `C:\Hicsum\venv`, installs Hicsum
and the database driver, writes the settings file `C:\Hicsum\.env` with a
random secret key (and every optional setting, switched off, with an
explanation), sets up the database, creates an IIS application pool and
website named **Hicsum** on port 80 (stopping the **Default Web Site** if it
uses port 80), and schedules the nightly jobs (step 7). This takes 3 to 10
minutes.

> **Installing without questions** (for example from a deployment tool):
> give the three answers on the command line instead.
>
> ```powershell
> powershell -ExecutionPolicy Bypass -File .\deploy\windows\install.ps1 -HostName attendance.example.edu -DatabaseUrl 'mssql://LOGIN:PASSWORD@SQLSERVER-NAME:1433/hicsum' -TimeZone America/New_York
> ```

**You should see**, at the end:

```text
Hicsum is running in IIS for attendance.example.edu.
```

## 5. Turn on HTTPS

1. **Import the certificate** if IT gave you a `.pfx` file (skip if it's
   already in the server's certificate store):

   ```powershell
   $pw = Read-Host -AsSecureString 'Certificate password'
   Import-PfxCertificate -FilePath C:\PATH\TO\certificate.pfx -CertStoreLocation Cert:\LocalMachine\My -Password $pw
   ```

2. **Add the HTTPS binding.** Open **IIS Manager** (Start, type `IIS`),
   expand the server, then **Sites**, select **Hicsum**, and choose
   **Bindings…** on the right. Choose **Add…**: Type **https**, Port
   **443**, Host name your web address, tick **Require Server Name
   Indication**, and pick your certificate under **SSL certificate**.
   **OK**, then **Close**.
3. **Send http:// visitors to https://.** Install
   [IIS URL Rewrite](https://www.iis.net/downloads/microsoft/url-rewrite)
   (64-bit, suggested options), then run the installer again (step 4). It
   sees URL Rewrite and adds the redirect to `C:\Hicsum\web.config`.

Open `https://YOUR-ADDRESS/healthz`; **you should see** `ok`.

HTTPS isn't optional for Hicsum: students sign in on their phones, and the
optional location check only works on `https://` pages.

> **A load balancer in front that handles HTTPS?** Skip steps 1 to 3
> and point the load balancer at this server's port 80. Hicsum already
> treats every visit as HTTPS (`--url-scheme=https` in `web.config`). Ask IT
> to allow port 80 on this server only from the load balancer.

> No certificate from IT? [win-acme](https://www.win-acme.com/) gets a free
> Let's Encrypt certificate for an IIS site, if the server is reachable from
> the internet on port 80.

## 6. Create your administrator and set it up

```powershell
C:\Hicsum\deploy\windows\manage.cmd createsuperuser
```

Choose a username, an email (optional) and a strong password. Then follow
**[Set up Hicsum for your institution](set-up.md)**. On this setup, wherever it
says `python manage.py`, type `C:\Hicsum\deploy\windows\manage.cmd`.

To change a setting, edit the settings file in Notepad, then restart the
site:

```powershell
notepad C:\Hicsum\.env
Restart-WebAppPool -Name Hicsum
```

## 7. The nightly jobs

The installer has already scheduled **Hicsum nightly jobs** in Task
Scheduler, once a night at `NIGHTLY_AT` (2:30 AM unless you change it). It
runs as the low-privilege **NETWORK SERVICE** account and does four things,
each only when it applies:

- reads the registrar's roster files, if `ROSTER_CSV_DIR` is set
  ([Rosters](../rosters.md));
- sends the absence alert emails that are due, if they're turned on;
- deletes the "one check-in per phone" records from finished check-ins;
- deletes terms past `RETENTION_DAYS_AFTER_TERM`, if it isn't `0`.

Check it:

```powershell
Get-ScheduledTask -TaskName 'Hicsum nightly jobs'
```

**You should see** a line with `Hicsum nightly jobs` and `Ready`. To run it
now: `Start-ScheduledTask -TaskName 'Hicsum nightly jobs'`. If you change
`NIGHTLY_AT` in `.env`, run the installer again to move the task.

The installer also schedules **Hicsum health check**, hourly: it checks the
site's jobs and settings and emails the administrators in `ALERT_EMAILS`
when something breaks. The same findings are on the **Site check** page
(signed in as an administrator).

## 8. Backups

Everything that matters is in the database, so your database team's SQL
Server backups cover Hicsum; make sure the `hicsum` database is included.
Also back up `C:\Hicsum\.env` (it holds the secret key and database
password) and the `C:\Hicsum\data` folder (roster files, if you use them)
with the server's regular backups.

The backups hold **confidential student records**, so **ask for them to be
encrypted**, and kept no longer than your retention period:

- **The database:** ask the database team to use SQL Server's backup
  encryption (`BACKUP DATABASE ... WITH ENCRYPTION`) or Transparent Data
  Encryption on the `hicsum` database. Azure SQL encrypts backups
  automatically.
- **`.env` and `data`:** ask that the server's backup tool encrypts them, or
  that the drive holding `C:\Hicsum` and its backups uses BitLocker.

**Prove the backups restore, on a schedule.** A backup only counts once a
restore of it has worked. Ask the database team to run a monthly restore
drill: `RESTORE VERIFYONLY` checks a backup file is readable, and restoring
it into a scratch database (`RESTORE DATABASE hicsum_verify FROM ...`)
proves it comes back whole. Before the pilot, do one full drill end to end,
including `.env` and the `data` folder.

## 8a. Security settings for this server

The installer already runs Hicsum under its own low-privilege IIS identity
(`IIS AppPool\Hicsum`), which can only read the program folder and write to
`logs` and `data`; makes `.env` readable only by administrators, SYSTEM, the
site and the nightly task; hides `.env`, `venv` and `.git` from the web; and
stops IIS advertising its version. The security headers (Content Security
Policy and the rest) come from Hicsum itself.

Once HTTPS works (step 5), add this to `C:\Hicsum\.env` and restart
(`Restart-WebAppPool -Name Hicsum`):

```
DJANGO_HSTS_SECONDS=3600
```

After a week without problems, raise it to `31536000` (one year).

Ask IT for:

- **TLS settings:** only TLS 1.2 and 1.3 on this server. Most institutions apply
  this with their Windows Server security baseline.
- **Windows updates:** this server in the normal monthly patching.
- **Logs:** Hicsum's log, including the audit trail of who did what, is in
  `C:\Hicsum\logs`. Ask IT to collect that folder with their log agent. For
  a log system that reads JSON, add `LOG_FORMAT=json` to `.env`. IIS's own
  request logs (in `C:\inetpub\logs\LogFiles`) record each visitor's
  address; Hicsum itself never stores students' addresses.

## 8b. Absence alert emails (optional)

Skip this unless your institution will use absence alert emails (see
[Security and privacy](../security.md#absence-alert-emails-optional)
for who to ask first). Add the mail team's answers to `C:\Hicsum\.env`
(`notepad C:\Hicsum\.env`):

```
ABSENCE_EMAILS=true
EMAIL_HOST=smtp-relay.example.edu
EMAIL_PORT=25
EMAIL_USE_TLS=false
DEFAULT_FROM_EMAIL=Class Attendance <attendance-noreply@example.edu>
```

(With a relay that needs a login, usually port 587, use `EMAIL_USE_TLS=true`
and also add `EMAIL_HOST_USER=...` and `EMAIL_HOST_PASSWORD=...`.) Save,
then restart:

```powershell
Restart-WebAppPool -Name Hicsum
C:\Hicsum\deploy\windows\manage.cmd send_absence_alerts --dry-run
```

**You should see** a list of the alerts that would go out tonight (often
none). Each instructor then turns alerts on for their own section.

## 9. Updating

Before you update, ask your database team for a fresh backup of the
`hicsum` database (or check that last night's finished), and note the
version you have now:

```powershell
cd C:\Hicsum
git describe --tags --always
```

Then download the list of versions and switch to the newest **released** one
(a version tag such as `v1.2.0`):

```powershell
git fetch --tags origin
git tag -l "v*" --sort=-v:refname | Select-Object -First 5
git -c advice.detachedHead=false checkout v1.2.0
powershell -ExecutionPolicy Bypass -File .\deploy\windows\install.ps1
```

Use the first version the `git tag` line lists in place of `v1.2.0`. If it
lists nothing, no version has been released yet: run `git checkout main` and
`git pull` instead, which gets the newest code (it may include changes still
being tested).

(Without Git, download and unzip the new version over `C:\Hicsum`, keeping
your `.env`, then run the installer.) It stops the site for the minute or
two the update takes (Windows can't replace files a running site has open),
keeps your settings, updates the packages (to the exact, checked versions in
`requirements-lock.txt`) and the database, and restarts the site. Avoid
class hours: a student checking in during those minutes would see an error.
Security fixes arrive as new versions: check the
[changelog](https://github.com/mrothlis/hicsum/blob/main/CHANGELOG.md)
monthly, or watch the repository on GitHub for releases.

**Going back to an earlier version.** If an update causes a problem, switch
the code back to the version you noted (for example
`git -c advice.detachedHead=false checkout v1.1.0`), ask the database team to
restore the backup made just before the update, then run the installer
again. Do both: the new version may have changed the database.

## 10. Troubleshooting

| Problem | What to do |
|---|---|
| See Hicsum's log | Open the newest file in `C:\Hicsum\logs`. |
| "HTTP Error 502.3 - Bad Gateway" or "502.5" | Python didn't start. Read the log; usually the database address in `.env` is wrong, or Python packages are missing (run the installer again). |
| "HTTP Error 500.19" | HttpPlatformHandler isn't installed (step 2.2), or the URL Rewrite module isn't and `web.config` has a rewrite rule. |
| "Bad Request (400)" | The address you typed isn't in `DJANGO_ALLOWED_HOSTS` in `.env`. Add it, then `Restart-WebAppPool -Name Hicsum`. |
| "CSRF verification failed" when signing in | Use the `https://` address; finish step 5. |
| The QR code on the projector points to the wrong address | Set `HICSUM_SITE_URL` in `.env` to the `https://` address students use, then restart. |
| `healthz` says `database unavailable` | See [Checking the connection](databases.md#checking-the-connection). For SQL Server, also check the SQL login can sign in, and that the server allows SQL logins (mixed-mode authentication). |
| The nightly task's "Last Run Result" isn't `0x0` | Run `C:\Hicsum\deploy\windows\manage.cmd run_nightly` in PowerShell to see the error. |
| Installer: "Python is not installed" | Install it for all users (step 2.3), then close and reopen PowerShell. |
| Installer: "running scripts is disabled" | Start it exactly as in step 4 (with `-ExecutionPolicy Bypass`). |
| Asking for help | `powershell -ExecutionPolicy Bypass -File C:\Hicsum\deploy\windows\support-bundle.ps1` (as administrator) collects versions, IIS state, logs and health results — with every secret replaced by `[hidden]` — into one zip to attach. Open it and look first: logs can still mention people's names. |

## 11. Removing it

```powershell
Import-Module WebAdministration
Stop-Website -Name Hicsum
Stop-WebAppPool -Name Hicsum
Start-Sleep -Seconds 5
Remove-Website -Name Hicsum
Remove-WebAppPool -Name Hicsum
Unregister-ScheduledTask -TaskName 'Hicsum nightly jobs' -Confirm:$false -ErrorAction SilentlyContinue
Unregister-ScheduledTask -TaskName 'Hicsum health check' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force C:\Hicsum
```

Ask your database team to remove the `hicsum` database once your records
retention schedule allows it, and restart the **Default Web Site** if you
use it.

## Appendix: try it on a Windows 10 or 11 PC (no IIS, no Docker)

For a test copy on your own PC that only you can open, with fictional
people. It changes nothing system-wide: no IIS, no Windows features, no
services, and it uses a port you choose (here **8001**; pick another if
something already answers there). It uses SQLite, which is fine for a trial
but not for real use. This appendix hasn't been run by the project on a
Windows PC yet; the same commands run in the Windows Server tests.

1. Install **Python 3.14** from python.org (step 2.3; "for all users" is not
   needed here) and **Git** (step 2.4).
2. In an ordinary PowerShell window (not as administrator):

   ```powershell
   cd $HOME\Documents
   git clone https://github.com/mrothlis/hicsum.git
   cd hicsum
   py -3 -m venv venv
   .\venv\Scripts\python.exe -m pip install --require-hashes -r requirements-lock.txt
   ```

3. Write the settings file. This makes a random secret key and keeps the
   database in the `data` folder:

   ```powershell
   $key = .\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(50))"
   $db = "sqlite:///" + ((Get-Location).Path -replace '\\', '/') + "/data/hicsum.sqlite3"
   New-Item -ItemType Directory -Force data | Out-Null
   Set-Content -Encoding utf8 .env -Value @(
     "DJANGO_SECRET_KEY=$key",
     "DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1",
     "DJANGO_CSRF_TRUSTED_ORIGINS=http://localhost:8001,http://127.0.0.1:8001",
     "HICSUM_SITE_URL=http://localhost:8001",
     "TIME_ZONE=America/New_York",
     "DATABASE_URL=$db"
   )
   ```

4. Set up the database and load the fictional sample data (choose your own
   password for the sample logins):

   ```powershell
   .\venv\Scripts\python.exe manage.py migrate
   .\venv\Scripts\python.exe manage.py collectstatic --noinput
   .\venv\Scripts\python.exe manage.py load_demo --yes --password try-it-out-123
   ```

5. Start it, and leave the window open while you use it:

   ```powershell
   .\venv\Scripts\python.exe -m waitress --listen=127.0.0.1:8001 config.wsgi:application
   ```

   Open <http://localhost:8001> and sign in as `demo.instructor`,
   `demo.ta`, `demo.student` or `demo.admin` with the password from step 4.
   Use a private window for the student to try check-in. **Ctrl+C** stops
   it.

Wherever the other guides say `python manage.py`, type
`.\venv\Scripts\python.exe manage.py` in the `hicsum` folder. To remove it,
delete the folder.
