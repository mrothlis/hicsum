# The LMS gradebook

## Today: a file for Brightspace's Grades, Import

1. In CougarVIEW (Brightspace), create a numeric grade item, for example
   **Attendance**, out of 100 (for a percentage) or out of the number of class
   meetings (for points).
2. In the tracker, make the section's *Grade item name* match it exactly
   (*Settings*).
3. *Report and export, For the CougarVIEW gradebook*: choose percentage or
   points, and Org Defined ID or Username, and download.
4. In Brightspace, *Grades, Import*, choose the file.

The file has an identifier column, one column named "*item* Points Grade",
and a last column named "End-of-Line Indicator" with `#` on every row, as
[D2L's import instructions](https://community.d2l.com/brightspace/kb/articles/3538-importing-grades)
describe. Dropped students are left out.

### Check the gradebook file in a test course

This format has been checked against D2L's documentation but **not yet
imported into a live CougarVIEW**. Identifiers are written as `#900123456`,
the way Brightspace's own exports write them. Before the pilot, import one
file into a test course and confirm it works; if the import rejects the `#`,
please open an issue.

Brightspace's built-in Attendance tool can't be filled in from outside: D2L
has no API for writing to its attendance registers. This tracker replaces it
rather than feeding it.

## Later: LTI 1.3 (optional)

Launch from a course link, roster sync (Names and Role Provisioning Services)
and an attendance score sent to the gradebook (Assignment and Grade Services).
Planned after version 1.0; it needs the LMS administrator to register the tool.
