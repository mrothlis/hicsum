# Notes for University System of Georgia institutions (optional)

Hicsum works at any college. This page collects a few notes for institutions
in the University System of Georgia (USG). They are pointers, not policy:
confirm each one with the office named, and check what USG and the Board of
Regents require before deciding locally.

| Topic | Note | Who confirms |
|---|---|---|
| LMS name | Many USG institutions use D2L Brightspace under a campus name (for example GeorgiaVIEW, or CougarVIEW at Columbus State University). Set `HICSUM_LMS_NAME` to the name your instructors know, so roster and gradebook help text uses it. The [Brightspace gradebook file](lms-lti.md#brightspace-d2l-a-file-for-grades-import) applies. | Your LMS administrator |
| Rosters | Banner is common in the USG. Hicsum doesn't read Banner directly; your registrar or IT can export the nightly [roster files](rosters.md#administrators-nightly-files-from-the-registrar), or instructors upload their own. | Registrar, IT |
| Retention | `RETENTION_DAYS_AFTER_TERM` should follow the USG records retention schedules for attendance records. | Registrar or records management |
| New software | Most institutions require a review before any new software is used, even free software. At Columbus State University this is a CARF filed with Legal Affairs. | Legal Affairs or your contracts office |
| Security review | Hand your information security office [security.md](security.md) and its [HECVAT-style summary](security.md#hecvat-style-summary). | Information security office |
| Open records | Records in Hicsum may be subject to the Georgia Open Records Act, alongside FERPA's protections for education records. | Legal Affairs |
| Accessibility | Give your accessibility office the [draft conformance report](accessibility.md) and ask them to complete the manual checks. | Accessibility office |
