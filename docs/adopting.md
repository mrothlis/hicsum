# For decision makers

A short brief for academic leaders, registrars and IT leaders deciding
whether to pilot Hicsum.

## What it does

Instructors take attendance on a one-tap grid, or turn on student check-in:
the classroom screen shows a code that changes every 30 seconds, and students
enter it on their phones after signing in with their institutional account. Totals,
percentages and the last date each student attended are calculated for them,
and a file in Brightspace's grade import format puts an attendance score in
the LMS gradebook.

## What it stores

Attendance marks are **confidential student records** (in the United States,
education records under FERPA; in Europe, personal data under the GDPR), so
Hicsum stores only what attendance needs: each student's name, roster ID,
institutional email and (optionally) LMS username; their enrollment status;
one mark per class meeting; and an optional short note. It stores no national
identification numbers, absence reasons, accommodation details, photos or
locations. Details are in [Security and privacy](security.md).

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

Office names vary between institutions; use whichever office holds each
responsibility at yours.

- [ ] **Legal, procurement or contracts office**: any review your institution
      requires before using new software, even free, open-source software.
- [ ] **Information security office**: data classification and a security
      review. Give them [Security and privacy](security.md). Ask them too
      before allowing the optional location check at check-in.
- [ ] **Central IT**: the server, web address, HTTPS certificate, backups and
      single sign-on (registering Hicsum with your SAML or OpenID Connect
      sign-in service; [what to send them](single-sign-on.md#step-2-send-the-request-to-your-identity-team)).
- [ ] **Registrar or student records office, and privacy or data protection
      office**: how privacy law applies, the retention period, whether these
      records are official attendance records, and whether absence alert
      emails may go to advisors.
- [ ] **Financial aid or student funding office**, where attendance affects
      aid or funding: whether the administrators' term-wide
      last-date-attended report should be used for their reporting.
- [ ] **Advising or student success office**, if you'll use absence alert
      emails: whether alerts should feed an existing early-alert process
      instead of, or as well as, email.
- [ ] **Mail team**, if you'll use absence alert emails: an outgoing mail
      server and a sender address.
- [ ] **Accessibility office**: review the [draft report](accessibility.md)
      and the extra check-in time feature.
- [ ] **Academic leadership or faculty governance**: any attendance policy
      the tool should reflect.
