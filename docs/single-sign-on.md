# Single sign-on (SSO)

With single sign-on, students, instructors and administrators sign in to Hicsum
with the same institutional account they use for email and the LMS. Nobody needs a
separate Hicsum password, and a student who scans the check-in code in class
signs in with the account they already know.

This guide assumes you have a working Hicsum (see [INSTALL.md](INSTALL.md))
and that someone else, usually an identity or IT security team, runs your
sign-in service. You don't need to know how SSO works inside. You need
to send that team a request, wait for their answer, and copy their answer into
Hicsum's settings file.

Plan on: 15 minutes to send the request, a few days for the identity team, 15
minutes to finish.

> **The short way.** On a Docker or Linux-service install, once your identity
> team has answered, run `sudo ./hicsum.sh sso` (or
> `sudo deploy/linux/hicsum-service.sh sso`). It asks for their answers one
> question at a time — with the exact Microsoft Entra ID steps on screen —
> writes the settings, restarts Hicsum, and records when the client secret
> expires so `sudo ./hicsum.sh check` warns 30 days before sign-in would
> break. The rest of this guide explains what each answer means and covers
> SAML and edge cases.

**Contents**

- [What changes for whom](#what-changes-for-whom)
- [Step 1. Find out which kind of SSO your institution uses](#step-1-find-out-which-kind-of-sso-your-institution-uses)
- [Step 2. Send the request to your identity team](#step-2-send-the-request-to-your-identity-team)
- [Step 3. Put their answer into Hicsum's settings](#step-3-put-their-answer-into-hicsums-settings)
- [Step 4. Restart and test](#step-4-restart-and-test)
- [Step 5. Turn off passwords for everyone but the break-glass account](#step-5-turn-off-passwords-for-everyone-but-the-break-glass-account)
- [How people are matched to their classes](#how-people-are-matched-to-their-classes)
- [Administrators and limiting who can sign in](#administrators-and-limiting-who-can-sign-in)
- [Every SSO setting](#every-sso-setting)
- [Troubleshooting](#troubleshooting)
- [For developers: try it with a test sign-in service](#for-developers-try-it-with-a-test-sign-in-service)
- [What has been tested](#what-has-been-tested)

---

## What changes for whom

| Who | Without SSO | With SSO |
|---|---|---|
| Students | Can't sign in unless an administrator makes them a password, which is not practical. Instructors take attendance by hand. | **Sign in with your institutional account** after scanning the class check-in code. Hicsum connects them to their roster entry automatically. |
| Instructors and TAs | Hicsum username and password | Institutional account. Their sections are waiting for them if they're listed as staff for a section ([staff.csv](rosters.md) or **Admin**). |
| Administrators | Username and password | Institutional account, if you set up an administrator group ([below](#administrators-and-limiting-who-can-sign-in)), or connected by hand. |
| Break-glass administrator | Username and password | **Unchanged.** Keep one local superuser account so you can still get in if single sign-on is down. |

In practice, **student self check-in needs SSO**. Without it, Hicsum still
works for instructors who take attendance themselves.

Hicsum works with both kinds of single sign-on (SSO):

- **SAML 2.0**: Shibboleth and InCommon, Microsoft ADFS, Microsoft Entra ID
  (formerly Azure AD), Okta, Google Workspace, Ping, CAS servers with SAML,
  and most others.
- **OpenID Connect (OIDC)**: Microsoft Entra ID, Okta, Google, Keycloak, Ping,
  and others.

Signing out of Hicsum does not sign the person out of their institutional account.
That is normal for single sign-on (SSO). On a shared or lab computer, students should
close the browser when they're done.

> **Before you start at a public institution:** connecting a new application to
> single sign-on usually needs approval, and attendance is part of a student's
> confidential student record. Ask your IT department how to request a new
> SSO connection (many institutions have a form for "new SSO application" or
> "SAML/OIDC integration"), and see [adopting.md](adopting.md#offices-to-involve)
> for the other offices to involve. Don't connect to the real sign-in service
> without approval.

---

## Step 1. Find out which kind of SSO your institution uses

Ask your IT help desk: "Do we connect new web applications to single sign-on
with SAML or OpenID Connect, and who handles those requests?" If they say
both, pick the one they prefer. If you have to choose yourself:

| Your single sign-on is... | Use |
|---|---|
| Shibboleth, or you're in InCommon | SAML |
| Microsoft ADFS | SAML |
| Microsoft Entra ID (Azure AD, Microsoft 365) | Either. OIDC is a little simpler. |
| Okta | Either. OIDC is a little simpler. |
| Google Workspace | OIDC for any Google account in your domain; SAML if your Google admin prefers it |
| Something else | Whatever your identity team supports |

You also need your **Hicsum web address**, for example
`https://attendance.example.edu`. It must be the address people really use,
with `https://`. SSO won't work on `http://` addresses other than `localhost`.

---

## Step 2. Send the request to your identity team

Copy the request for your kind of SSO, replace `attendance.example.edu` with
your Hicsum address everywhere, and send it the way your IT department asks
(ticket, form or email).

### If you use SAML

> **Subject: New SAML application: Hicsum (class attendance)**
>
> We are setting up Hicsum, a class attendance tool, at
> https://attendance.example.edu. Students, instructors and staff need to sign
> in to it with their institutional accounts. Students sign in on their phones to
> check in to class.
>
> Our service provider (SP) details:
>
> - SP metadata URL: `https://attendance.example.edu/sso/saml/campus/metadata/`
> - Entity ID: `https://attendance.example.edu/sso/saml/campus/metadata/`
> - Assertion Consumer Service (ACS) URL, HTTP-POST binding:
>   `https://attendance.example.edu/sso/saml/campus/acs/`
> - Sign-on URL (where sign-in starts):
>   `https://attendance.example.edu/accounts/login/`
> - We need signed assertions (SHA-256). SP-initiated sign-in only.
>
> Please release these attributes, for students as well as employees:
>
> - **Email address** (required), e.g. `mail` /
>   `urn:oid:0.9.2342.19200300.100.1.3`. For students this should be the same
>   address our class rosters use.
> - **First name and last name** (`givenName`, `sn`)
> - **Student ID** (optional but recommended): the same ID our rosters use
>   (for example the SIS ID or the LMS's org-defined ID). It lets us match a
>   student whose roster email differs from their sign-in email.
> - **Group or affiliation** (optional), e.g. `eduPersonAffiliation`, if we
>   want to limit who can sign in, and a group for Hicsum administrators if
>   you can make one
> - A stable person identifier, if you have one (`eduPersonPrincipalName`,
>   `subject-id`, or a persistent NameID)
>
> Please send back: your IdP **entity ID**, your IdP **metadata URL** (or the
> metadata file, or the sign-on URL plus signing certificate), and the exact
> names of the attributes you'll release.

### If you use OpenID Connect

> **Subject: New OpenID Connect application: Hicsum (class attendance)**
>
> We are setting up Hicsum, a class attendance tool, at
> https://attendance.example.edu. Students, instructors and staff need to sign
> in to it with their institutional accounts. Students sign in on their phones to
> check in to class.
>
> Please register a confidential web application (authorization code flow):
>
> - Redirect URI: `https://attendance.example.edu/sso/oidc/campus/login/callback/`
> - Sign-in starts at: `https://attendance.example.edu/accounts/login/`
> - Scopes: `openid email profile`
> - We use PKCE and a client secret.
>
> Claims we need, for students as well as employees: `email` (required),
> `given_name`, `family_name`. Optional: a student ID claim holding the same
> ID our rosters use, and a `groups` (or `roles`) claim if we want to limit
> who can sign in and mark Hicsum administrators.
>
> Please send back: the **issuer URL**, the **client ID**, and the **client
> secret** (through a secure channel, not plain email), and the exact claim
> names for the student ID and groups if you include them.

**Notes for specific services** (pass along if your identity team asks):

- **Microsoft Entra ID, OIDC.** App registration, platform "Web", redirect URI
  as above. The issuer URL is
  `https://login.microsoftonline.com/<tenant ID>/v2.0`. Use the tenant ID, not
  `common` or `organizations`. Entra sends `email` only if the account has a
  mail address; add the optional claims `email`, `given_name`, `family_name`
  under **Token configuration**, and **Add groups claim** if you want groups
  (it sends group object IDs, so use those IDs in `SSO_ADMIN_GROUPS`). If
  students are in a separate tenant, ask your identity team how they connect
  third-party apps for students.
- **Microsoft Entra ID, SAML.** Enterprise application, "Non-gallery".
  Identifier = the entity ID above, Reply URL = the ACS URL above. The default
  claims (email address, given name, surname) already match Hicsum. The
  metadata URL is on the **SAML Certificates** card ("App Federation Metadata
  Url").
- **ADFS.** Relying party trust from the SP metadata URL above. Claim rules:
  send E-Mail-Addresses, Given-Name and Surname as the outgoing claim types of
  the same names.
- **Shibboleth / InCommon.** Load the SP metadata URL; release `mail`,
  `givenName`, `sn`, `eduPersonPrincipalName`, and `eduPersonAffiliation` if
  you want to limit sign-in. If your federation requires it, give Hicsum a
  signing certificate ([SSO_SAML_SP_CERT](#saml)).
- **Okta.** OIDC "Web Application", sign-in redirect URI as above. Issuer is
  `https://<your-okta-domain>/oauth2/default` (or your custom authorization
  server). For groups, add a `groups` claim to the ID token.
- **Google.** In Google Cloud Console, create an OAuth client ID of type "Web
  application" with the redirect URI above. Issuer is
  `https://accounts.google.com`. Google has no groups claim, so set
  `SSO_ALLOWED_EMAIL_DOMAINS` to your domains to keep out personal Gmail
  accounts.

---

## Step 3. Put their answer into Hicsum's settings

Open the settings file. On a server installed with the
[Linux server with Docker guide](install/linux-docker.md):

```sh
sudo nano /opt/hicsum/.env
```

Other setups keep the same settings elsewhere: see
[Changing a setting](install/set-up.md#changing-a-setting).

Go to the end of the file and paste the block for your service from below,
replacing the example values with what your identity team sent. Then save
(Ctrl+O, Enter) and exit (Ctrl+X).

Every block starts with the same three lines. Change the domains to your
institutional email domains, **including the one students use**:

```sh
# --- Single sign-on ---
SSO_ALLOWED_EMAIL_DOMAINS=example.edu,students.example.edu
SSO_BUTTON_LABEL=Sign in with your institutional account
```

`SSO_ALLOWED_EMAIL_DOMAINS` makes sure only accounts from your institution can sign
in. Always set it. List every domain separated by commas. Subdomains are
included automatically, so `example.edu` alone also allows
`students.example.edu`. Hicsum refuses to start with SSO turned on and this
setting empty, and says so in its log. Only if you really mean to let any
email domain in (for example, your sign-in service already allows only your
own people), set `SSO_ALLOW_ANY_DOMAIN=true` instead.

### SAML, when they send a metadata URL (most common)

```sh
SSO_PROTOCOL=saml
SSO_SAML_IDP_ENTITY_ID=https://idp.example.edu/idp/shibboleth
SSO_SAML_IDP_METADATA_URL=https://idp.example.edu/idp/shibboleth
```

The entity ID is usually a URL but is just a name. Copy it exactly. For
Microsoft Entra ID it looks like `https://sts.windows.net/<tenant ID>/`; for
ADFS, `http://adfs.example.edu/adfs/services/trust`.

### SAML, when they send a sign-on URL and a certificate instead

Save the certificate they sent as a file in Hicsum's data folder:

```sh
sudo mkdir -p /opt/hicsum/data/sso
sudo nano /opt/hicsum/data/sso/idp-certificate.pem
```

Paste the certificate, including the `-----BEGIN CERTIFICATE-----` and
`-----END CERTIFICATE-----` lines, save and exit. Then in `.env`:

```sh
SSO_PROTOCOL=saml
SSO_SAML_IDP_ENTITY_ID=https://idp.example.edu/idp/shibboleth
SSO_SAML_IDP_SSO_URL=https://idp.example.edu/idp/profile/SAML2/Redirect/SSO
SSO_SAML_IDP_CERT_FILE=/data/sso/idp-certificate.pem
```

(`/opt/hicsum/data` on the server is `/data` inside Hicsum's container, which
is why the path starts with `/data`. On a [Linux server without
Docker](install/linux-service.md) or [Windows](install/windows-iis.md), use the
file's real path.)

### OpenID Connect: Microsoft Entra ID

```sh
SSO_PROTOCOL=oidc
SSO_OIDC_ISSUER=https://login.microsoftonline.com/00000000-0000-0000-0000-000000000000/v2.0
SSO_OIDC_CLIENT_ID=11111111-1111-1111-1111-111111111111
SSO_OIDC_CLIENT_SECRET=paste-the-client-secret-value-here
```

### OpenID Connect: Okta

```sh
SSO_PROTOCOL=oidc
SSO_OIDC_ISSUER=https://example.okta.com/oauth2/default
SSO_OIDC_CLIENT_ID=0oa1example2client3
SSO_OIDC_CLIENT_SECRET=paste-the-client-secret-here
```

### OpenID Connect: Google

```sh
SSO_PROTOCOL=oidc
SSO_OIDC_ISSUER=https://accounts.google.com
SSO_OIDC_CLIENT_ID=123456789-example.apps.googleusercontent.com
SSO_OIDC_CLIENT_SECRET=paste-the-client-secret-here
```

### OpenID Connect: anything else

The issuer URL is the address that has `/.well-known/openid-configuration`
after it. Ask for it by that description if your identity team uses another
name.

### The student ID, and other attribute or claim names

If your identity team releases a student ID, tell Hicsum its name, for
example:

```sh
SSO_ATTR_STUDENT_ID=bannerID
```

It must hold the same value as the `campus_id` column of your rosters (see
[rosters.md](rosters.md)). Hicsum already looks for the common names of the
other attributes (see [Every SSO setting](#attribute-and-claim-names)), so
usually you add nothing else. If your identity team uses a name Hicsum
doesn't know, add a line, for example `SSO_ATTR_GROUPS=memberOf`.

To keep the client secret out of `.env`, put it in a file readable only by
Hicsum and use `SSO_OIDC_CLIENT_SECRET_FILE=/data/sso/client-secret` instead.
Every setting that holds a certificate, key or secret has a `_FILE` form.

---

## Step 4. Restart and test

On a Docker server:

```sh
cd /opt/hicsum
sudo ./hicsum.sh restart
sudo ./hicsum.sh check
```

(Other setups: see [Restarting](install/set-up.md#restarting).)

If `restart` stops with a message starting with `RuntimeError` or
`ImproperlyConfigured`, it names the setting that is missing or wrong. Fix it
in `.env` and restart again.

Then test, ideally with a test section that has your own student test account
on its roster:

1. Open a **private (incognito) browser window**, go to your Hicsum address
   and click **Sign in**.
2. You should see a **Sign in with your institutional account** button. Click it.
3. Sign in on your single sign-on page. You come back to Hicsum. An instructor
   sees **My sections**.
4. Ask one instructor who is listed as staff for a section to try it. They
   should see their own sections.
5. Have a student (or a test student account on a roster) open a check-in
   link while check-in is open, and sign in. They should be checked in, not
   shown "We couldn't find you on a class roster".
6. Check your break-glass account still works: in another private window,
   sign in with your local superuser username and password.

If something goes wrong, see [Troubleshooting](#troubleshooting).

---

## Step 5. Turn off passwords for everyone but the break-glass account

Once single sign-on works, you can stop everyone else from using Hicsum
passwords. Add to `.env`:

```sh
LOCAL_LOGIN=admins-only
```

and restart. Now:

- The sign-in page shows only the single sign-on button, plus a small link for the
  **break-glass administrator account** that opens the Admin sign-in page.
- Only **superuser** accounts (the ones made with
  `sudo ./hicsum.sh create-admin` or `createsuperuser`) can sign in with a
  password, on either page. Everyone else, including administrators who
  aren't superusers, gets the same "enter a correct username and password"
  message as for a wrong password, and should use the single sign-on button.

Keep at least one superuser account with a strong password stored somewhere
safe (a password manager your institution approves). It's your way in if
single sign-on is down or misconfigured. To go back, remove the line and
restart.

---

## How people are matched to their classes

When someone signs in with their institutional account, Hicsum finds their account in
this order:

1. **Someone who signed in with SSO before**: the same account as last time,
   recognized by the stable ID the sign-in service sends (never by email).
2. **An existing Hicsum account with the same email address** (upper/lower
   case doesn't matter). This is how instructors and TAs are matched: listing
   them in `staff.csv` by email creates their account ahead of time, with
   their sections waiting for them.
3. **Nobody**: a new account is created. This is what happens for most
   students the first time. To refuse instead, set
   `SSO_AUTO_CREATE_USERS=false`; then only people who already have an account
   can sign in, which in practice turns off student self check-in.

Then, if the account isn't connected to a student yet, Hicsum connects it to
the **roster entry with the same email address, or the same student ID** (if
`SSO_ATTR_STUDENT_ID` is set and the sign-in service sends it). It only does
this when exactly one unclaimed roster entry matches, and records
`auth.student_linked` in the audit trail. From then on, that student can check
in and, if the instructor allows it, see their own attendance.

That's why roster emails matter. If a student sees "We couldn't find you on a
class roster", their roster email differs from their institutional email and no
student ID matched. Fix the email in the roster file and upload it again (or
in **Admin, Students**), or set up the student ID; their next sign-in links
them.

With OpenID Connect, if the sign-in service says an email address is not
verified (the `email_verified` claim is `false`), the person is refused,
because anyone could have typed that address. Services that never send the
claim (Microsoft Entra ID, for one) are not affected. To refuse sign-ins that
don't send `email_verified` at all, set `SSO_OIDC_REQUIRE_EMAIL_VERIFIED=true`.

### Administrator accounts and single sign-on

Step 2 above never connects a first single sign-on to an **administrator**
account (one with **Staff status**) or a **superuser** account. If someone
could get an email address that matches an administrator's, for example
through a reused or misconfigured address, they would otherwise get that
administrator's rights, including every section's attendance. The person sees
"This is an administrator account" and can keep signing in with their
username and password (until you turn on `LOCAL_LOGIN=admins-only`).

Accounts that do sign in with a password are covered by Hicsum's own
two-factor sign-in: by default administrators must set up an authenticator
app at their next password sign-in (`TWO_FACTOR_REQUIRED` in
[the administration reference](admin-reference.md#settings)). Single
sign-ons are never asked twice; your identity provider's MFA covers them.

To connect an administrator's single sign-on to their account, use one of these:

- **By hand.** Ask your identity team for the person's stable ID (the value
  of the `SSO_ATTR_UID` attribute, the persistent NameID, or for OpenID
  Connect the `sub` claim). Sign in as a superuser, open **Admin, Social
  accounts, Add social account**, choose the person's account as **User**,
  provider `campus`, and the stable ID as **UID**. Save. Their next
  sign-in uses that account.
- **With a setting, for a short time.** Add `SSO_LINK_STAFF_BY_EMAIL=true` to
  the settings file and restart. Ask the person to sign in with the institution
  button once. Remove the line again and restart. Once connected, later
  sign-ins work without the setting.

Superuser accounts need `SSO_LINK_SUPERUSERS=true` instead (or as well), so
your break-glass account stays password-only unless you decide otherwise.

---

## Administrators and limiting who can sign in

| Role | How it's set with SSO |
|---|---|
| Student | Automatic: connected to their roster entry by email or student ID. |
| Instructor or TA | Listed as staff for a section: by email in `staff.csv`, or in the section's staff list in **Admin, Sections** (the account must exist first). |
| Administrator | Either give their account **Staff status** in **Admin, Users** by hand, or let a directory group decide (below). Administrators can see every section's attendance and the term-wide reports. |

Hicsum has no chair, advisor or registrar roles. See
[decisions.md](decisions.md) for why.

**Administrators from a directory group.** Ask your identity team for a group
(for example `hicsum-admins`) and to send group membership. Then:

```sh
SSO_ADMIN_GROUPS=hicsum-admins
```

At every sign-in, members of that group become Hicsum administrators and
people who have left the group lose it. Each change is recorded in the audit
trail (`auth.sso_admin_role`). Superusers are never changed. With Microsoft
Entra ID, groups arrive as long ID numbers; use the group's **Object ID**.
Keep this group small: administrators can see every student's attendance.

**Only some people may sign in.** Usually everyone with an institutional account in
your domains is fine, since people only see sections they teach or are on the
roster for. To narrow it anyway:

```sh
SSO_ALLOWED_GROUPS=faculty,staff,student,hicsum-admins
```

Anyone with none of those values in their group or affiliation attribute sees
"Your account isn't allowed to sign in here". Values are compared without
regard to upper/lower case. With Shibboleth, `eduPersonAffiliation` values
such as `faculty`, `staff`, `student` and `employee` work well here. **Don't
leave students out**, or they can't check in.

---

## Every SSO setting

All go in `.env` (or wherever your setup keeps its settings). After changing
any, restart Hicsum.

### General

| Setting | What it does | Example |
|---|---|---|
| `SSO_PROTOCOL` | Turns SSO on: `saml` or `oidc`. Empty or missing means off. | `saml` |
| `SSO_BUTTON_LABEL` | Text on the sign-in button. | `Sign in with your institutional account` |
| `SSO_ALLOWED_EMAIL_DOMAINS` | Only these email domains may sign in (subdomains included). **Always set this**, and include the student domain. | `example.edu` |
| `SSO_ALLOWED_GROUPS` | If set, only people with one of these group/affiliation values may sign in. | `faculty,staff,student` |
| `SSO_ADMIN_GROUPS` | People with one of these values become administrators; others lose it at their next sign-in. | `hicsum-admins` |
| `SSO_AUTO_CREATE_USERS` | Create accounts for people who match no existing account (most students). Default `true`. | `false` |
| `SSO_ALLOW_ANY_DOMAIN` | Start even though `SSO_ALLOWED_EMAIL_DOMAINS` is empty, letting every email domain in. Default `false`. | `true` |
| `SSO_LINK_SUPERUSERS` | Let SSO sign in to a superuser account with the same email. Default `false`. | `true` |
| `SSO_LINK_STAFF_BY_EMAIL` | Let a first SSO sign-in connect to an administrator (staff) account with the same email. Default `false`; see [Administrator accounts and single sign-on](#administrator-accounts-and-single-sign-on). | `true` |
| `LOCAL_LOGIN` | `everyone` (default) or `admins-only` (passwords for superusers only). `admins-only` needs SSO on. | `admins-only` |
| `SSO_SECRET_EXPIRES` | When the OIDC client secret (or SAML signing certificate) expires, as YYYY-MM-DD. Read by `hicsum.sh check`, which warns 30 days ahead and fails once it has passed. The `sso` command records it for you. | `2027-06-30` |

### SAML

| Setting | What it does |
|---|---|
| `SSO_SAML_IDP_ENTITY_ID` | **Required.** The sign-in service's entity ID. |
| `SSO_SAML_IDP_METADATA_URL` | Where to read its metadata (re-read every 4 hours, so certificate changes are picked up). |
| `SSO_SAML_IDP_SSO_URL` | Instead of a metadata URL: its single sign-on URL (HTTP-Redirect binding)... |
| `SSO_SAML_IDP_CERT` or `SSO_SAML_IDP_CERT_FILE` | ...and its signing certificate (the text, or a path to a file with it). |
| `SSO_SAML_IDP_SLO_URL` | Optional single logout URL. |
| `SSO_SAML_SP_ENTITY_ID` | Hicsum's own entity ID. Default: the metadata URL, `https://<your address>/sso/saml/campus/metadata/`. Only change it if your identity team insists. |
| `SSO_SAML_SP_CERT` / `SSO_SAML_SP_KEY` (or `_FILE`) | Optional certificate and private key for Hicsum, if your federation wants signed requests or encrypted assertions. Both or neither. Make one with `openssl req -x509 -newkey rsa:3072 -nodes -days 3650 -subj "/CN=attendance.example.edu" -keyout sp-key.pem -out sp-cert.pem` and put the files in `data/sso/`. |
| `SSO_SAML_WANT_ASSERTION_ENCRYPTED` | `true` to require encrypted assertions (needs the SP certificate). Default `false`. |
| `SSO_SAML_WANT_ASSERTION_SIGNED` / `SSO_SAML_WANT_MESSAGE_SIGNED` | Which signature to require. Defaults `true` / `false`. If your service signs only the whole response, set the first `false` and the second `true`; something must always be signed. |
| `SSO_SAML_ORGANIZATION_NAME`, `SSO_SAML_ORGANIZATION_URL`, `SSO_SAML_CONTACT_EMAIL` | Optional, shown in Hicsum's metadata. Some federations (InCommon) want them. |

### OpenID Connect

| Setting | What it does |
|---|---|
| `SSO_OIDC_ISSUER` | **Required.** Issuer URL (the part before `/.well-known/openid-configuration`). |
| `SSO_OIDC_CLIENT_ID` | **Required.** Client (application) ID. |
| `SSO_OIDC_CLIENT_SECRET` or `SSO_OIDC_CLIENT_SECRET_FILE` | **Required.** Client secret, or a path to a file holding it. |
| `SSO_OIDC_SCOPES` | Default `openid,email,profile`. |
| `SSO_OIDC_TOKEN_AUTH_METHOD` | Only if your service requires it: `client_secret_post` or `client_secret_basic`. |
| `SSO_OIDC_REQUIRE_EMAIL_VERIFIED` | Refuse sign-ins that don't send `email_verified=true`. Default `false` (only an explicit `false` is refused). |

### Attribute and claim names

Each takes a comma-separated list of names to try, in order. You only need
these if your identity team uses a name not in the defaults.

| Setting | Used for | Names tried by default |
|---|---|---|
| `SSO_ATTR_EMAIL` | Email (required) | `email`, `mail`, `urn:oid:0.9.2342.19200300.100.1.3`, `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress`, `emailAddress`, `upn`, `preferred_username` |
| `SSO_ATTR_FIRST_NAME` | First name | `given_name`, `givenName`, `firstName`, `urn:oid:2.5.4.42`, `.../claims/givenname` |
| `SSO_ATTR_LAST_NAME` | Last name | `family_name`, `sn`, `surname`, `lastName`, `urn:oid:2.5.4.4`, `.../claims/surname` |
| `SSO_ATTR_FULL_NAME` | Name, if first/last are missing | `name`, `displayName`, `urn:oid:2.16.840.1.113730.3.1.241` |
| `SSO_ATTR_STUDENT_ID` | Matching a student to the roster's `campus_id` | `student_id`, `studentID`, `studentNumber`, `employeeNumber`, `urn:oid:2.16.840.1.113730.3.1.3`. Set it to your institution's attribute name to be sure the right value is used. |
| `SSO_ATTR_GROUPS` | `SSO_ALLOWED_GROUPS`, `SSO_ADMIN_GROUPS` | `groups`, `roles`, `memberOf`, `eduPersonAffiliation`, `eduPersonScopedAffiliation`, `eduPersonEntitlement` (and their `urn:oid` names), Microsoft `.../claims/groups` and `.../claims/role` |
| `SSO_ATTR_UID` | (SAML) recognizing a returning person | `sub`, `subject-id`, `eduPersonPrincipalName`, Entra `objectidentifier`, `oid`. Falls back to the NameID; ask for a **persistent** NameID. Email is not used. |

### Addresses your identity team needs

Replace `attendance.example.edu` with your address.

| | SAML | OpenID Connect |
|---|---|---|
| Metadata / entity ID | `https://attendance.example.edu/sso/saml/campus/metadata/` | (none) |
| Where responses come back | ACS: `https://attendance.example.edu/sso/saml/campus/acs/` | Redirect URI: `https://attendance.example.edu/sso/oidc/campus/login/callback/` |
| Where sign-in starts | `https://attendance.example.edu/accounts/login/` | `https://attendance.example.edu/accounts/login/` |

These use `https://` only if Hicsum knows it's behind HTTPS: the installers'
`DJANGO_BEHIND_HTTPS_PROXY=true` does that. Check by opening the metadata URL
(SAML): every address in it should start with `https://`.

---

## Troubleshooting

When single sign-on is refused, Hicsum shows a page saying why, and writes a
line starting with `Single sign-on refused` or `Single sign-on failed` to its
log. To see the log on a Docker server:

```sh
cd /opt/hicsum
sudo ./hicsum.sh logs
```

(Other setups: see [Reading the log](install/set-up.md#reading-the-log).)

| What you see | What to do |
|---|---|
| No single sign-on button on the sign-in page | `SSO_PROTOCOL` isn't set, or Hicsum wasn't restarted. |
| `RuntimeError: SSO_PROTOCOL=... needs ...` when starting | A required setting is missing. The message names it. |
| `ImproperlyConfigured: ... SSO_ALLOWED_EMAIL_DOMAINS is empty` when starting | Set `SSO_ALLOWED_EMAIL_DOMAINS` to your email domains (or `SSO_ALLOW_ANY_DOMAIN=true`). |
| The sign-in service says the redirect URI or reply URL doesn't match | The address registered with your identity team must match exactly, including `https://`, `/sso/...` and the trailing `/`. Send them the table above again. If Hicsum shows `http://` addresses, set `DJANGO_BEHIND_HTTPS_PROXY=true`. |
| "Single sign-on did not send your email address" | Ask your identity team to release the email attribute/claim, for students too. If they send it under an unusual name, set `SSO_ATTR_EMAIL`. |
| "Your email address isn't verified" | OpenID Connect sent `email_verified=false` (or didn't send it, with `SSO_OIDC_REQUIRE_EMAIL_VERIFIED=true`). Ask your identity team. |
| "This email address can't sign in here" | The email's domain isn't in `SSO_ALLOWED_EMAIL_DOMAINS`. Students often have a different domain; add it. |
| "Your account isn't allowed to sign in here" | The person has none of the `SSO_ALLOWED_GROUPS` values. Check what your identity team sends, and that students are included. |
| "This is an administrator account" | The email belongs to an administrator or superuser account, which single sign-on doesn't connect to on its own. See [Administrator accounts and single sign-on](#administrator-accounts-and-single-sign-on). |
| "This account is turned off" | The account's **Active** box is unticked in **Admin, Users**. |
| "No account for you yet" | `SSO_AUTO_CREATE_USERS=false` and the person has no account. |
| A student signs in but sees "We couldn't find you on a class roster" | Their roster email differs from their institutional email, and no student ID matched. Fix the roster email, or set `SSO_ATTR_STUDENT_ID` ([above](#how-people-are-matched-to-their-classes)). If two roster entries share the email or ID, neither is linked; fix the duplicate. |
| An instructor signs in but sees no sections | They aren't listed as staff for any section with the email their single sign-on sends. Fix the email in `staff.csv` and upload it again. If they already got a new, separate account, add that account as the section's staff instead. |
| "Single sign-on didn't finish", log says `not signed` | Your service doesn't sign the assertion. Ask it to (preferred), or set `SSO_SAML_WANT_ASSERTION_SIGNED=false` and `SSO_SAML_WANT_MESSAGE_SIGNED=true`. |
| "Single sign-on didn't finish", log mentions `audience` or `destination` | The entity ID or ACS URL registered with your identity team doesn't match Hicsum's metadata. Send them the metadata URL again. |
| "Single sign-on didn't finish", log mentions `certificate` or `signature validation failed` | The IdP certificate changed. With a metadata URL, restart Hicsum to re-read it now. With `SSO_SAML_IDP_CERT_FILE`, replace the file with the new certificate. |
| Students sign in on their phone but end up back at the sign-in page | The phone's browser is blocking cookies, or the address they opened differs from `HICSUM_SITE_URL` (for example `http://` instead of `https://`). Check that the check-in QR code uses your real `https://` address. |

---

## For developers: try it with a test sign-in service

You can try both kinds of SSO on your own computer with
[Keycloak](https://www.keycloak.org/), a free sign-in server, without touching
any real institutional system.

1. Start Keycloak (needs Docker):

   ```sh
   docker run -p 8080:8080 -e KC_BOOTSTRAP_ADMIN_USERNAME=admin \
     -e KC_BOOTSTRAP_ADMIN_PASSWORD=admin quay.io/keycloak/keycloak start-dev
   ```

2. Open http://localhost:8080, sign in as `admin` / `admin`, and create a
   realm named `campus`. Add a user whose email matches a student in the demo
   roster (`./hicsum.sh demo` or `python manage.py load_demo`), with a
   password, and a group `hicsum-admins` if you want to try administrator
   groups.
3. **OIDC:** create a client `hicsum`, turn on **Client authentication**,
   set the redirect URI to
   `http://localhost:8000/sso/oidc/campus/login/callback/`, and copy the secret
   from **Credentials**. For groups, add a "Group Membership" mapper with claim
   name `groups` and **Full group path** off. Then run Hicsum with:

   ```sh
   SSO_PROTOCOL=oidc
   SSO_OIDC_ISSUER=http://localhost:8080/realms/campus
   SSO_OIDC_CLIENT_ID=hicsum
   SSO_OIDC_CLIENT_SECRET=<the secret>
   SSO_ALLOWED_EMAIL_DOMAINS=example.edu
   SSO_ADMIN_GROUPS=hicsum-admins
   ```

4. **SAML:** create a SAML client with client ID
   `http://localhost:8000/sso/saml/campus/metadata/`, valid redirect URI
   `http://localhost:8000/sso/saml/campus/*`, and master SAML processing URL
   `http://localhost:8000/sso/saml/campus/acs/`. Under **Keys**, turn off
   **Client signature required**. Add "User Property" mappers for `email`,
   `firstName` and `lastName` (SAML attribute names `email`, `givenName`,
   `sn`), and a "Group list" mapper named `memberOf` for groups. Then:

   ```sh
   SSO_PROTOCOL=saml
   SSO_SAML_IDP_ENTITY_ID=http://localhost:8080/realms/campus
   SSO_SAML_IDP_METADATA_URL=http://localhost:8080/realms/campus/protocol/saml/descriptor
   SSO_ALLOWED_EMAIL_DOMAINS=example.edu
   SSO_ADMIN_GROUPS=hicsum-admins
   ```

Under the hood, Hicsum uses [django-allauth](https://docs.allauth.org/) for
the SAML and OpenID Connect exchange (SAML through OneLogin's python3-saml).
Settings are built in `config/sso.py`; matching, roster linking and roles are
in `hicsum/sso.py`. This part of Hicsum is adapted from
[Syllabrary](https://github.com/mrothlis/syllabrary).

---

## What has been tested

- **Automated tests, on every change** (`pytest tests/test_sso.py
  tests/test_hardening.py`): building the SAML and OpenID Connect settings,
  refusing a missing email domain, reading the student ID, creating a
  student's account and linking it to the roster by email or by student ID,
  matching an instructor by email, refusing other domains, unverified emails
  and administrator accounts, `SSO_AUTO_CREATE_USERS=false`, administrator
  groups, and `LOCAL_LOGIN=admins-only` refusing passwords for everyone but
  superusers. These tests stand in for the sign-in service; they don't
  talk to a real one.
- **Not yet tested:** a sign-in against a real identity provider, or
  against Keycloak as described above. Until someone does, treat SSO as
  needing a careful trial on a test server before go-live. If you try it,
  please tell us what worked ([SUPPORT.md](../SUPPORT.md)).
