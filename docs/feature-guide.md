# How Hicsum works: a feature guide

This guide walks through everything Hicsum does, one role at a time:
instructors, students and administrators. Every screenshot comes from
**Example University**, a fictional institution with made-up people and
courses (the demo data from `load_demo`). Technical words are explained in the
[glossary](glossary.md).

To install Hicsum, start with [Install: choose your setup](INSTALL.md); for
every option in depth, see the [Administration reference](admin-reference.md).

## Contents

- [The big picture](#the-big-picture)
- [Instructors](#instructors)
- [Students](#students)
- [Administrators](#administrators)
- [Accessibility](#accessibility)
- [Feature summary](#feature-summary)
- [Rebuilding the screenshots](#rebuilding-the-screenshots)

---

## The big picture

- **Instructors** take attendance on a computer or phone with one tap per
  student, or let students check themselves in with a code on the projector.
  Using Hicsum is each instructor's choice.
- **Students** sign in with their institutional account, type or scan the code, and
  (if allowed) see their own record.
- **Administrators** set Hicsum up, see every section, and get a term-wide
  last-date-attended report.
- Hicsum reports attendance; it never changes grades by itself. Instructors
  who want an attendance score in the LMS gradebook download a file.

Sign-in uses your institutional account (see [Single sign-on](single-sign-on.md)):

![The sign-in page with a username and password form.](screenshots/sign-in.png)

---

## Instructors

### My sections

After signing in, instructors see the sections they teach this term.

![My sections: two section cards, BIOL 1107-01 and HIST 2111-03, with their meeting days and times.](screenshots/instructor-home.png)

### A section's class meetings

Each section has four tabs: **Class meetings**, **Roster**, **Report and
export** and **Settings**. **Add scheduled meetings** adds a meeting for every
class day of the term in one step; **Add meeting** adds one more. **Take
today's attendance** opens today's meeting.

![A section page: the Take today's attendance button, a table of class meetings with their status, and buttons to add scheduled or extra meetings.](screenshots/section.png)

### Taking attendance

Everyone starts as Present. Tap anyone who's Absent, Late or Excused, then
**Save attendance**. After the first save, each change saves as you make it.
Each mark shows a letter and a word, never color alone. The section page
lists students who have missed several classes in a row.

![The attendance grid on a computer: one row per student with Present, Absent, Late and Excused buttons.](screenshots/attendance-grid.png)

On a phone, the grid becomes one card per student with four large buttons.

<img src="screenshots/attendance-grid-phone.png" width="300" alt="The attendance grid on a phone: one card per student, with four large buttons for Present, Absent, Late and Excused.">

### Student check-in

Turn on **Student check-in** in Settings. In class, open the meeting and press
**Start student check-in**, then put the projector page on screen. The code
changes every 30 seconds, so a photo sent to a friend soon stops working. The
QR code opens the check-in page with the code filled in, and the typed code
and web address are always shown for anyone without a camera. The count of
students checked in updates as they arrive. Check-in closes by itself after 20
minutes, or when you press **Close check-in**.

![The projector page: a large six-character code, a QR code, a countdown until the code changes, and how many students have checked in.](screenshots/projector.png)

Start check-in **before** saving the grid, so students who don't check in show
as absent. Mark anyone without a phone by hand.

### Optional safeguards against checking in for a friend

Under **Check-in safeguards** in Settings, instructors can turn on any of:

- **Confirm each check-in**: check-ins wait on the grid until you confirm
  them (one at a time, or all at once).
- **One check-in per phone or computer**: a browser that checked in one
  student can't check in another for the same meeting.
- **Check location** (only if your institution allows it): check-ins from too far
  away wait for you to confirm. Only pass or fail is kept, never where the
  student was.

![The attendance grid with check-ins waiting to be confirmed, and a Confirm all waiting check-ins button.](screenshots/confirm-checkins.png)

None of these is foolproof; see [Check-in safeguards](security.md#check-in-safeguards-optional).

### The roster

The roster shows who's enrolled. Instructors can upload an LMS grades export
(such as Brightspace's, with Org Defined ID) or any CSV with a student ID
column, and see who will be added, return or be marked dropped before
anything is saved. Past marks are never deleted. **Extra check-in time** gives
a student more minutes to check in; the reason is never recorded.

![The roster page: enrolled students with their IDs and emails, an Extra check-in time option, and the roster upload form.](screenshots/roster.png)

### Report and export

The report shows each student's percentage, counts of Present, Late, Absent
and Excused, last date attended, and every mark. Download everything as a
spreadsheet, or a gradebook file for your LMS (see [LMS and LTI](lms-lti.md)).
Every download is marked "CONFIDENTIAL" in its file name and recorded in the audit trail.

![The attendance report: one row per student with percentage, counts, last attended date and a mark for each meeting.](screenshots/report.png)

### Settings

Each section has its own settings: student check-in, when a check-in counts
as late and how much a late counts, the optional safeguards, whether students
see their own record, optional absence alert emails, and the gradebook item
name. Options your institution hasn't allowed don't appear.

![The section settings page, grouped into Check-in, Check-in safeguards, Students, Absence alert emails and Gradebook.](screenshots/settings.png)

### Absence alert emails (optional)

If your institution allows them, an instructor can choose to email a student (and
optionally their advisor) after a number of absences. Alerts go out
overnight, once per student; the section page lists who is due tonight, so a
wrong mark can be fixed before anything is sent. Excused absences don't count.

---

## Students

### Checking in

Students scan the QR code or open the web address, sign in with their institution
account, and type the code.

<img src="screenshots/student-checkin.png" width="300" alt="The student check-in page on a phone: one field for the code on the screen and a Check in button."> <img src="screenshots/student-checked-in.png" width="300" alt="The confirmation on a phone: You're checked in, with the class and time.">

If check-in doesn't work, the page tells them to ask the instructor, who can
mark them present. See the [student guide](student-guide.md).

### My attendance

Unless the institution or the instructor turns it off, students see their own
marks and totals for each class, and nobody else's.

<img src="screenshots/student-record.png" width="300" alt="My attendance on a phone: a card per class with counts of Present, Late, Absent and Excused and the percentage attended.">

---

## Administrators

### Every section, and the Admin pages

Administrators see every section (each time they open one that isn't theirs,
it's logged) and the [Admin pages](glossary.md#admin-pages) for terms,
sections, staff, students, accounts and the read-only audit trail. Rosters can
come from instructors' uploads or the registrar's nightly files
([Rosters](rosters.md)).

### Last date attended, by term

The **Last attended** report covers every student in every section of a term,
one row per student or per course, with a CSV download. Because faculty use is
voluntary, it says which courses use Hicsum, lists each student's courses
that don't, and never shows a course that isn't using Hicsum as missed.

![The last date attended report: which courses use Hicsum, then one row per student with their Hicsum courses and last attended dates, and courses not using Hicsum.](screenshots/admin-last-attended.png)

Agree with your registrar and financial aid office how this report may be used
before relying on it.

---

## Accessibility

Hicsum is built to meet WCAG 2.1 AA: real tables and labelled radio groups,
text as well as color, large touch targets, saves announced to screen
readers, and nothing that animates. Automated checks run on every page shown
here on every change; manual checks with screen readers are still to be done.
See the [accessibility conformance report (draft)](accessibility.md).

---

## Feature summary

| Feature | Who | On by default? | Site setting |
|---|---|---|---|
| One-tap attendance grid, computer and phone | Instructors, TAs | Yes | |
| Student check-in with rotating code and QR | Instructors, students | Each instructor turns it on | Needs single sign-on |
| Confirm each check-in | Instructors | No | |
| One check-in per phone or computer | Instructors | No | |
| Location check | Instructors | No | `CHECKIN_LOCATION_ALLOWED` |
| Extra check-in time for a student | Instructors | Per student | `CHECKIN_EXTENDED_MINUTES` |
| Roster upload with preview | Instructors | Yes | |
| Nightly roster files | Administrators | No | `ROSTER_CSV_DIR` |
| Report, spreadsheet and gradebook downloads | Instructors (TAs if allowed) | Yes | `HICSUM_LMS_NAME` |
| Notes on marks | Instructors | Yes | `HICSUM_NOTES_ENABLED` |
| On-screen alert for absences in a row | Instructors | Yes | `ABSENCE_STREAK_ALERT` |
| Absence alert emails | Instructors | No | `ABSENCE_EMAILS`, `ABSENCE_EMAILS_TO_ADVISORS` |
| Students see their own record | Students | Yes (instructor can turn off) | `STUDENT_SELF_VIEW` |
| Term-wide last date attended | Administrators | Yes | |
| Audit trail | Administrators | Always | |
| Retention purge | Administrators | No (keep everything) | `RETENTION_DAYS_AFTER_TERM` |
| LTI 1.3 | | Not built yet | See [LMS and LTI](lms-lti.md) |

---

## Rebuilding the screenshots

The screenshots come from the same browser checks CI runs. With a demo site
running (`python manage.py load_demo --yes --password PASSWORD`, with
`HICSUM_INSTITUTION_NAME="Example University"`,
`CHECKIN_LOCATION_ALLOWED=true` and `ABSENCE_EMAILS=true`):

```sh
cd tests/browser
npm install
PASSWORD=PASSWORD SCREENSHOT_DIR=../../docs/screenshots node check_pages.js
```
