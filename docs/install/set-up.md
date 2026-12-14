# Set up Hicsum for your institution

Hicsum is installed and running. This guide is the same for every kind of
install: it turns a blank Hicsum into one your instructors can use. Plan on
an hour, plus waiting for IT staff if you set up single sign-on or nightly
roster files.

## Contents

- [Running a command on your setup](#running-a-command-on-your-setup)
- [Changing a setting](#changing-a-setting)
- [Restarting](#restarting)
- [Reading the log](#reading-the-log)
- [1. Create your administrator login](#1-create-your-administrator-login)
- [2. Your institution's name and look](#2-your-institutions-name-and-look)
- [3. Terms and sections](#3-terms-and-sections)
- [4. Rosters](#4-rosters)
- [5. Instructors and teaching assistants](#5-instructors-and-teaching-assistants)
- [6. Single sign-on](#6-single-sign-on)
- [7. Choices your institution makes](#7-choices-your-institution-makes)
- [8. Absence alert emails (optional)](#8-absence-alert-emails-optional)
- [9. The LMS gradebook](#9-the-lms-gradebook)
- [Go-live checklist](#go-live-checklist)

---

## Running a command on your setup

This guide writes commands as `python manage.py something`. Type them like
this on your setup:

| Your setup | Type instead of `python manage.py` |
|---|---|
| [Linux server with Docker](linux-docker.md) | `sudo ./hicsum.sh manage` (in `/opt/hicsum`) |
| [Linux server without Docker](linux-service.md) | `sudo hicsum-manage` |
| [Windows Server with IIS](windows-iis.md) | `C:\Hicsum\deploy\windows\manage.cmd` |
| [Azure Container Apps](azure.md) | See [Running a command](azure.md#running-a-command) |
| [AWS ECS](aws.md) | See [Running a command](aws.md#running-a-command) |
| [Google Cloud Run](google-cloud.md) | See [Running a command](google-cloud.md#running-a-command) |

## Changing a setting

Every setting is listed in the
[Administration reference](../admin-reference.md#settings).

| Your setup | Where settings live |
|---|---|
| Linux with Docker | `sudo nano /opt/hicsum/.env` |
| Linux without Docker | `sudo nano /opt/hicsum/.env` |
| Windows Server | `notepad C:\Hicsum\.env` |
| Azure | [Changing a setting](azure.md#changing-a-setting) |
| AWS ECS | [Changing a setting](aws.md#changing-a-setting) |
| Google Cloud Run | [Set it up for your institution](google-cloud.md#7-set-it-up-for-your-institution) |

A setting takes effect after a restart. On the cloud platforms, saving a
setting restarts Hicsum for you.

## Restarting

| Your setup | Command |
|---|---|
| Linux with Docker | `sudo ./hicsum.sh restart` (in `/opt/hicsum`) |
| Linux without Docker | `sudo systemctl restart hicsum` |
| Windows Server | `Restart-WebAppPool -Name Hicsum` (PowerShell as administrator) |

A restart takes a few seconds. Avoid class hours if you can: a student who
checks in during those seconds gets an error and has to try again.

## Reading the log

The log records errors, refused sign-ins, and the audit trail of who did what.

| Your setup | Command |
|---|---|
| Linux with Docker | `sudo ./hicsum.sh logs` |
| Linux without Docker | `sudo journalctl -u hicsum -n 100` (the nightly job: `-u hicsum-nightly`) |
| Windows Server | The files in `C:\Hicsum\logs` |
| Azure | `az containerapp logs show --name hicsum --resource-group $RG --tail 50` |
| AWS ECS | ECS console: **Clusters, default, Services, hicsum, Logs** |
| Google Cloud Run | Console: **Cloud Run, hicsum, Logs** |

---

## 1. Create your administrator login

Skip this if your install guide already had you create one.

```sh
python manage.py createsuperuser
```

Choose a username, your email address and a long password. This is your
**break-glass account**: keep it even after single sign-on works, and store its
password in a password manager your institution approves.

Sign in at your Hicsum address. Administrators see two extra links at the top:
**Last attended** (the term-wide report) and **Admin**.

## 2. Your institution's name and look

Set these two [settings](#changing-a-setting) and [restart](#restarting):

```sh
HICSUM_SITE_NAME=Attendance
HICSUM_INSTITUTION_NAME=Example University
```

The site name is shown in the page header and browser tab; the institution
name appears on printed reports. To change the look further (logo, colors),
copy the templates you want to change into a folder and point `THEME_DIR` at
it; see the [Administration reference](../admin-reference.md#your-own-look).

## 3. Terms and sections

Hicsum needs to know the term and the sections that will use it. Choose one:

- **Nightly files from the registrar (recommended once you go beyond a
  pilot).** Your registrar or IT staff exports `terms.csv`, `sections.csv`,
  `enrollments.csv` and `staff.csv` each night into a folder Hicsum reads.
  The columns are in [Rosters](../rosters.md#administrators-nightly-files-from-the-registrar).
  Set `ROSTER_CSV_DIR` to that folder, restart, and try it now with
  `python manage.py sync_rosters`. After that, the nightly job reads them at
  `NIGHTLY_AT` (2:30 AM by default).
- **By hand (fine for a pilot).** In **Admin, Terms**, add the term with its
  start and end dates. In **Admin, Sections**, add each section: term, the
  section ID your SIS uses, subject, course and section number, title, meeting
  days (`MTWRF` style) and times. The meeting days and dates let instructors
  add all their class meetings with one button.

Faculty use is voluntary. You don't need to load every section at your institution,
only the ones whose instructors want to use Hicsum.

## 4. Rosters

Students come from one of two places:

- `enrollments.csv`, if you set up nightly files in step 3. Each night's file
  is the whole class: students no longer listed are marked dropped with that
  day's date (their past marks are kept).
- **The instructor**, who uploads a roster on the section's **Roster** page:
  a Brightspace (D2L) grades export, or any CSV with a student ID column. The
  instructor sees who will be added and dropped before saving. See
  [Rosters](../rosters.md#instructors-upload-a-file).

The student's **email address** (or student ID) is what connects them to
their single sign-on, so make sure the roster has the same address your
sign-in sends.

## 5. Instructors and teaching assistants

An instructor sees only the sections they're listed on.

- **With nightly files**, `staff.csv` lists each section's instructors and TAs
  by email. Hicsum creates their accounts ahead of time; with single sign-on
  they just sign in.
- **By hand**, in **Admin, Users**, add the person (with single sign-on, an
  account is created the first time they sign in, so you can ask them to sign
  in once first). Then in **Admin, Sections**, open the section and add them
  under **Section staff members** with the role instructor or TA. Tick **Can
  export** for anyone who should download the section's records.

Without single sign-on, give each instructor a password in **Admin, Users**
and ask them to change it.

## 6. Single sign-on

Students need single sign-on to check in themselves. Follow
**[Single sign-on](../single-sign-on.md)**: it has the request to send your
identity team, the settings to paste in, how to test, and how to turn off
passwords for everyone but your break-glass account. Start it early, as the
identity team's part can take days or weeks.

## 7. Choices your institution makes

Each of these is a [setting](#changing-a-setting). The defaults are safe for a
pilot, but someone should decide them on purpose before go-live. The offices
that usually decide are listed in
[Offices to involve](../adopting.md#offices-to-involve).

| Choice | Setting | Default | Who usually decides |
|---|---|---|---|
| How long to keep a term's records after it ends | `RETENTION_DAYS_AFTER_TERM` | `0` (keep everything) | Registrar, records management, under your records retention schedule |
| Students see their own record (each instructor can still turn it off) | `STUDENT_SELF_VIEW` | `true` | Registrar or academic leadership |
| Instructors may write short notes on marks | `HICSUM_NOTES_ENABLED` | `true` | Registrar (notes become part of the student's record) |
| Instructors may turn on the location check | `CHECKIN_LOCATION_ALLOWED` | `false` | Security and privacy office |
| Instructors may turn on absence alert emails | `ABSENCE_EMAILS`, `ABSENCE_EMAILS_TO_ADVISORS` | `false` | Registrar, advising |
| On-screen alert to the instructor after this many absences in a row | `ABSENCE_STREAK_ALERT` | `3` | Faculty or academic affairs |
| How long check-in stays open, and the extra time for students who need it | `CHECKIN_MAX_MINUTES`, `CHECKIN_EXTENDED_MINUTES` | `20`, `10` | Faculty |

With `RETENTION_DAYS_AFTER_TERM` set, the nightly job deletes terms that ended
longer ago than that. To see what would be deleted first, run
`python manage.py purge_expired_terms --dry-run`.

## 8. Absence alert emails (optional)

If your institution allows them (`ABSENCE_EMAILS=true`), instructors can choose to
email a student, and optionally their advisor, after a number of absences.
Hicsum needs your institution's mail server to send them. Ask your mail team for an
SMTP relay and add:

```sh
EMAIL_HOST=smtp.example.edu
EMAIL_PORT=587
EMAIL_USE_TLS=true
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
DEFAULT_FROM_EMAIL=attendance@example.edu
```

Until `EMAIL_HOST` is set, emails are written to the log instead of sent,
which is a safe way to see what would go out. To see what tonight's run would
send, use `python manage.py send_absence_alerts --dry-run`. Read
[Absence alert emails](../security.md#absence-alert-emails-optional) for the
privacy points to clear first. The Linux-without-Docker, Windows and cloud
guides each have an "Absence alert emails" step with details for that setup.

## 9. The LMS gradebook

Hicsum doesn't change grades by itself. Instructors who want an attendance
score in the gradebook download a file and import it into the LMS. See
[LMS and LTI](../lms-lti.md) for how it works with Brightspace (D2L) and
others, and the plans for LTI 1.3.

---

## Go-live checklist

Work through this before the first real class uses Hicsum. Your install guide
may add a few checks of its own.

**Approvals**

- [ ] Your institution's reviews are done: security, privacy (attendance is a
      confidential student record), accessibility, records retention, and
      contract or software review. See
      [Offices to involve](../adopting.md#offices-to-involve).
- [ ] The choices in [step 7](#7-choices-your-institution-makes) were made by the
      right office, and the settings match.

**The server**

- [ ] The site opens at its real `https://` address with a padlock and no
      certificate warning, on a computer and on a phone using cellular data.
- [ ] `HICSUM_SITE_URL` is that same address, so the check-in QR code points
      to it. Open a check-in on the projector page and scan it with a phone.
- [ ] `DJANGO_DEBUG` is not `true`.
- [ ] Backups run every night, a copy is kept off the server, and you have
      restored one on a test machine. The backup passphrase (if your setup
      uses one) is saved off the server.
- [ ] The nightly job ran last night: the log has no `Roster sync failed` or
      `Absence alerts failed` lines, and with nightly roster files, today's
      changes are in.
- [ ] Fictional demo data was **not** loaded on this server (or it was
      rebuilt since).
- [ ] Someone receives the server's updates and Hicsum's release notes, and
      knows how to update ([your install guide](../INSTALL.md)).

**Sign-in**

- [ ] Single sign-on works for an instructor and for a student account.
- [ ] `SSO_ALLOWED_EMAIL_DOMAINS` includes the student email domain.
- [ ] `LOCAL_LOGIN=admins-only` is set, and the break-glass account still
      works.
- [ ] Only the people who need it are administrators (they can see every
      section's attendance).

**A test section**

- [ ] A test section with a test student goes through the whole cycle: add
      meetings, take attendance by hand, run a student check-in from a phone,
      download the report and the gradebook file, and import the gradebook
      file into a test course in your LMS.
- [ ] If absence alert emails are allowed: one test alert arrived from the
      right address and didn't land in spam.

**People**

- [ ] Instructors in the pilot have the
      [instructor quick start](../instructor-guide.md), and students know
      where to get help ([student guide](../student-guide.md)).
- [ ] Your help desk knows Hicsum exists and who to pass questions to.
