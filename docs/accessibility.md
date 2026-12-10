# Accessibility (draft)

**Target: WCAG 2.1 Level AA.** This is a working summary, not yet a full
Accessibility Conformance Report; that report, criterion by criterion in the
ITI VPAT 2.5 layout, is part of milestone 3.

## What is checked automatically

On every change, CI opens every main page in Chromium and runs axe-core's
WCAG 2.0 and 2.1 A and AA rules: sign-in, the section pages, the attendance
grid, the projector view, the student check-in page on a phone-sized screen,
and the student's own record. All pass as of version 0.1.

## How the design meets it

- **Attendance grid.** A real table with row and column headers. Each
  student's marks are a group of radio buttons with a group label naming the
  student, so a screen reader says "Attendance for Abernathy, Avery, Present,
  selected". Each mark shows a letter and a word, never colour alone. Saves are
  announced in a polite live region. Buttons are at least 44 by 44 pixels.
- **Check-in.** The QR code always has the typed code and the web address next
  to it. The check-in page is one field and one button.
- **Time.** Students who need more time can be given extra check-in minutes
  (`CHECKIN_EXTENDED_MINUTES`), and instructors can always mark anyone by hand.
- **Projector.** White on black, very large type, the countdown in words.
- **Motion.** Nothing animates; reduced-motion settings are respected.

## Still needs a person to check

Screen readers (NVDA, JAWS, VoiceOver on iOS and macOS, TalkBack), keyboard
only, 200% and 400% zoom, Windows high contrast, and voice control. Please
report what you find.
