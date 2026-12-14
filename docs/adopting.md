# For decision makers

A short brief for provosts, registrars, deans and CIOs deciding whether to
pilot Hicsum.

## What it does

Instructors take attendance on a one-tap grid, or turn on student check-in:
the classroom screen shows a code that changes every 30 seconds, and students
enter it on their phones after signing in with their campus account. Totals,
percentages and the last date each student attended are calculated for them,
and a file in Brightspace's grade import format puts an attendance score in
the LMS gradebook.

## What it stores

Attendance marks are **student education records under FERPA**, so the
tracker stores only what attendance needs: each student's name, roster ID,
campus email and (optionally) LMS username; their enrollment status; one mark
per class meeting; and an optional short note. It stores no Social Security
numbers, absence reasons, accommodation details, photos or locations. Details
are in [Security, privacy and FERPA](security.md).

## Where it runs

On your institution's own server or cloud account. The project's maintainers
have no access to any installation. A small virtual machine (2 CPU cores,
4 GB of memory) is a reasonable starting size; this has not yet been measured
with real class loads.

## Support and cost

Free under the MIT License. Community support only: no vendor, no SLA. Your
costs are hosting and staff time.

## A suggested pilot

1. Install a test copy with fictional data (`manage.py load_demo`) and let
   the offices below try it.
2. After approvals, run one term with a few instructors who volunteer, with
   rosters uploaded by the instructors themselves.
3. Review: did check-in save time, did the gradebook file import cleanly,
   what did students and the help desk report.

## Offices to involve

At a University System of Georgia institution, see also
[Notes for USG institutions](usg.md).


- [ ] **Legal or contracts office**: the review your institution requires
      before using new software, even free software (at Columbus State
      University, a CARF filed with Legal Affairs).
- [ ] **Information security office**: data classification and a security
      review. Hand them [security.md](security.md). Ask them too before
      allowing the optional location check at check-in.
- [ ] **Central IT**: the server, web address, HTTPS certificate, backups and
      campus sign-on (registering Hicsum with your SAML or OpenID Connect
      sign-in service; [what to send them](single-sign-on.md#step-2-send-the-request-to-your-identity-team)).
- [ ] **Registrar**: FERPA practice, the retention period, whether these
      records are official attendance records, and whether absence alert
      emails may go to advisors.
- [ ] **Financial aid**: whether the administrators' term-wide
      last-date-attended report should be used for their reporting.
- [ ] **Advising or student success office**, if you'll use absence alert
      emails: whether alerts should feed an existing early-alert process
      instead of, or as well as, email.
- [ ] **Mail team**, if you'll use absence alert emails: an outgoing mail
      server and a sender address.
- [ ] **Accessibility office**: review the [draft report](accessibility.md)
      and the extra check-in time feature.
- [ ] **Provost's office or faculty senate**: any attendance policy the tool
      should reflect.
