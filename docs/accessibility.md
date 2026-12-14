# Accessibility conformance report (DRAFT)

**Status: draft, for an institution's accessibility review. Not a final
VPAT/ACR.** It follows the structure of the ITI VPAT® 2.5 (WCAG edition) and
the WCAG 2.1 success criteria at levels A and AA. Automated testing and a
review of the templates are done; **manual testing with a keyboard and screen
readers is not yet done**, so criteria that need a person to judge are marked
"Needs manual check". An institution adopting Hicsum should complete those
checks (or have its accessibility office do so) before relying on this
report.

| | |
|---|---|
| Product | Hicsum (open-source class attendance) |
| Version | 0.1 alpha (`main` branch), December 2026 |
| Standard | WCAG 2.1, levels A and AA |
| Evaluation methods | axe-core 4.14 automated rules (WCAG 2.0 and 2.1, A and AA) in Chromium on 14 pages, as an instructor, a student on a phone-sized screen and an administrator, with no violations; CI repeats this on every change ([tests/browser](../tests/browser/check_pages.js)). Review of templates, stylesheets and scripts |
| Not yet evaluated | Screen readers (NVDA, JAWS, VoiceOver on iOS and macOS, TalkBack), keyboard-only completion of every task, Windows high contrast / forced colors, 200% and 400% zoom on every page, speech input |
| Out of scope | Django's built-in Admin pages (used by administrators; maintained by the Django project, which publishes its own accessibility work). The automated checks visit the Admin home page for information only |

Pages checked automatically: sign-in; the instructor's section list; a
section's main page, roster, settings, and report pages; the attendance grid
on a computer and on a phone; the attendance grid with check-ins waiting to be
confirmed; the projector page; the student check-in page and the student's
own record on a phone; and, as an administrator, the section list and the term-wide last-attended
report.

## How the design supports accessibility

- **Attendance grid.** A real table with row and column headers. Each
  student's marks are a group of radio buttons with a group label naming the
  student, so a screen reader can say "Attendance for Abernathy, Avery,
  Present, selected". Each mark shows a letter and a word, never color alone.
  Saves are announced in a polite live region. Buttons are at least 44 by 44
  pixels.
- **Check-in.** One labelled field and one button, with the hint linked to
  the field. The QR code always has the typed code and the web address next
  to it, so nobody needs a camera.
- **Time.** Students who need more time can be given extra check-in minutes
  (`CHECKIN_EXTENDED_MINUTES`), and instructors can always mark anyone by hand.
  The check-in page tells students that.
- **Projector.** Very large type, high contrast, and the countdown in words.
- **Motion.** Nothing animates, and reduced-motion settings are respected.
- **Phones.** Every page is designed for a phone first and a computer second.

## Table 1: WCAG 2.1 Level A

| Criterion | Status | Remarks |
|---|---|---|
| 1.1.1 Non-text Content | Supports | The logo mark is decorative and hidden from assistive technology; the QR code has the typed code and address beside it; form controls are labelled |
| 1.2.1 Audio-only and Video-only (Prerecorded) | Not applicable | No audio or video |
| 1.2.2 Captions (Prerecorded) | Not applicable | |
| 1.2.3 Audio Description or Media Alternative (Prerecorded) | Not applicable | |
| 1.3.1 Info and Relationships | Supports (needs manual check) | Headings in order, landmarks, labelled fields with hints, tables with header cells, radio groups with group labels. Automated checks pass |
| 1.3.2 Meaningful Sequence | Supports (needs manual check) | Reading order follows the source order |
| 1.3.3 Sensory Characteristics | Supports | Instructions don't rely on shape, color or position alone |
| 1.4.1 Use of Color | Supports (needs manual check) | Every mark has a letter and a word as well as a color; waiting check-ins are labelled in text |
| 1.4.2 Audio Control | Not applicable | No audio |
| 2.1.1 Keyboard | Needs manual check | All controls are native links, buttons, radio buttons and form fields; a full keyboard-only pass is pending |
| 2.1.2 No Keyboard Trap | Needs manual check | No custom widgets that capture focus |
| 2.1.4 Character Key Shortcuts | Supports | No single-key shortcuts |
| 2.2.1 Timing Adjustable | Supports (needs review) | Check-in is time-limited on purpose: the code changes every 30 seconds (the current and previous code are accepted) and check-in closes after 20 minutes. This is the point of the activity (essential exception). Alternatives: per-student extra check-in time, and the instructor can mark anyone by hand. Sign-in lasts 24 hours without activity by default; an institution that sets `DJANGO_SESSION_HOURS` below 20 should note this criterion is then affected |
| 2.2.2 Pause, Stop, Hide | Supports (needs review) | The projector page updates the code and check-in count while check-in is open; this is essential to the activity and it stops when check-in closes. The code is not announced repeatedly (`aria-live="off"`). Nothing else moves or updates by itself |
| 2.3.1 Three Flashes or Below Threshold | Supports | No flashing content |
| 2.4.1 Bypass Blocks | Supports | "Skip to main content" link and landmarks |
| 2.4.2 Page Titled | Supports | Every page has a specific title |
| 2.4.3 Focus Order | Needs manual check | Source order is logical; errors appear in an alert at the top of the form |
| 2.4.4 Link Purpose (In Context) | Supports (needs manual check) | Links are descriptive; "Sign out" includes the username for screen readers |
| 2.5.1 Pointer Gestures | Supports | No multipoint or path-based gestures |
| 2.5.2 Pointer Cancellation | Supports | Native controls activate on release |
| 2.5.3 Label in Name | Supports (needs manual check) | Visible labels are the accessible names |
| 2.5.4 Motion Actuation | Not applicable | Nothing responds to device motion |
| 3.1.1 Language of Page | Supports | `lang="en"` on every page |
| 3.2.1 On Focus | Supports | Focus never changes context |
| 3.2.2 On Input | Supports (needs manual check) | On the attendance grid, after the first save, choosing a mark saves it in place and announces it; it doesn't move focus or change the page. The page says "Changes save as you make them" once saved |
| 3.3.1 Error Identification | Supports | Errors are described in text next to the field and in an alert at the top |
| 3.3.2 Labels or Instructions | Supports | Every field has a label, and hints where needed (for example "Six letters and numbers. Capitals don't matter.") |
| 4.1.1 Parsing | Supports | In WCAG 2.1 this criterion is always met for HTML (per the WCAG 2.2 note) |
| 4.1.2 Name, Role, Value | Supports (needs manual check) | Native HTML controls; radio groups and buttons expose their state |

## Table 2: WCAG 2.1 Level AA

| Criterion | Status | Remarks |
|---|---|---|
| 1.2.4 Captions (Live) | Not applicable | |
| 1.2.5 Audio Description (Prerecorded) | Not applicable | |
| 1.3.4 Orientation | Supports | Works in portrait and landscape |
| 1.3.5 Identify Input Purpose | Supports | The sign-in fields have `autocomplete` (username, current-password). Other fields don't collect personal information about the user |
| 1.4.3 Contrast (Minimum) | Supports (needs manual check) | Automated contrast checks pass on every checked page. A custom theme (`THEME_DIR`) must keep 4.5:1 |
| 1.4.4 Resize Text | Needs manual check | Sizes are in relative units; 200% zoom not yet checked on every page |
| 1.4.5 Images of Text | Supports | No images of text; the code on the projector is real text |
| 1.4.10 Reflow | Supports (needs manual check) | Designed for 320-pixel-wide screens; the student pages and the attendance grid are checked automatically at phone width. Wide reports scroll inside their own region, as data tables may |
| 1.4.11 Non-text Contrast | Needs manual check | Focus outlines and control borders are designed for 3:1; not yet measured |
| 1.4.12 Text Spacing | Needs manual check | No fixed-height text containers by design |
| 1.4.13 Content on Hover or Focus | Supports | No tooltips or hover pop-ups |
| 2.4.5 Multiple Ways | Supports | Sections are reached from the section list and from links in reports; a small site with a consistent navigation bar |
| 2.4.6 Headings and Labels | Supports | Headings and labels describe their content |
| 2.4.7 Focus Visible | Supports (needs manual check) | A visible focus outline on every control |
| 3.1.2 Language of Parts | Supports | All interface text is English; student names are not marked up by language |
| 3.2.3 Consistent Navigation | Supports | The same header and navigation on every page |
| 3.2.4 Consistent Identification | Supports | The same words for the same things throughout |
| 3.3.3 Error Suggestion | Supports | Errors say how to fix them (for example "Choose who gets the absence alert, or leave the number empty") |
| 3.3.4 Error Prevention (Legal, Financial, Data) | Supports | Roster uploads show every change for review before anything is saved; past marks are never deleted by an upload; marks can be changed afterwards |
| 4.1.3 Status Messages | Supports (needs manual check) | Saves, check-in results and messages use `role="status"` or polite live regions; errors use `role="alert"` |

## Known issues

None recorded yet. Please report what you find through the
[issue tracker](https://github.com/mrothlis/hicsum/issues) (a bug report
saying which page, browser and assistive technology).

## Keeping this report current

The automated checks run on every change, so a new automated failure stops
the change. The manual checks above should be repeated before each major
release and whenever a page's layout changes. When they are done, record who
did them, with which assistive technology and browser, and update each
"Needs manual check".
