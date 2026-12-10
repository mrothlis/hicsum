# Campus single sign-on

Sign-in uses the same settings as [Syllabrary's single sign-on guide](https://github.com/mrothlis/syllabrary/blob/main/docs/single-sign-on.md):
`SSO_PROTOCOL=saml` or `oidc`, the identity provider's details, and
`SSO_ALLOWED_EMAIL_DOMAINS`. Everything in `config/sso.py` is described there.

What's different here:

- **Students sign in too.** Each account is connected to the roster entry with
  the same email address, or with the same student ID if your identity
  provider sends one: set `SSO_ATTR_STUDENT_ID` to the attribute or claim name
  campus IT gives you. Include student email domains in
  `SSO_ALLOWED_EMAIL_DOMAINS` (subdomains count: `example.edu` also allows
  `students.example.edu`).
- **Instructors** are matched by email to the staff listed for each section.
- `SSO_ADMIN_GROUPS` makes members of a group administrators.

## What to ask your identity team

The redirect URL (OpenID Connect) is `https://your-address/sso/oidc/campus/login/callback/`.
For SAML, the service provider metadata is at `https://your-address/sso/saml/campus/metadata/`.
Release: email, given name, family name, and if possible the student ID.

The sign-in flow has automated tests; it has not yet been tried with a live
campus identity provider.
