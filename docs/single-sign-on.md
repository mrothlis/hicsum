# Campus single sign-on

Single sign-on (SSO) lets instructors and students sign in to Hicsum with the
same campus account they use for email and the LMS. **Students need it to
check in**: Hicsum has no "type your student ID" check-in, by design
([decisions](decisions.md)), so without SSO only people an administrator has
given a username and password can sign in.

Every campus sets up sign-in a little differently, but almost all of them
speak one of two standard languages, and Hicsum speaks both. This guide helps
you work out which one your campus uses, tells you exactly what to hand your
IT office, and how to turn it on.

You'll need: a working Hicsum site at its final web address with HTTPS (see
[Install](install/README.md)), and someone in your central IT or identity
team who can register a new application. Plan on a few days of back and
forth with them; the Hicsum side takes about 15 minutes.

## What Hicsum supports

| Sign-in method | Supported? | Notes |
|---|---|---|
| **SAML 2.0** | Yes | Works with Shibboleth / InCommon, Microsoft Entra ID (Azure AD), Microsoft ADFS, Okta, Google Workspace, Ping, and other SAML services |
| **OpenID Connect (OIDC)** | Yes | Works with Microsoft Entra ID, Okta, Google, Keycloak, Ping, and other OIDC services |
| CAS (Apereo CAS protocol) | No, but usually not needed | Most CAS servers can also speak SAML or OIDC. Ask IT to register Hicsum that way |
| LDAP or Active Directory passwords typed into Hicsum | No | On purpose: Hicsum never sees campus passwords. Your directory almost certainly has a SAML or OIDC service in front of it |
| Sign-in handled by a web server in front of Hicsum (`REMOTE_USER` or a trusted header, such as `mod_shib` or an authenticating proxy) | No | Use Hicsum's own SAML support instead |
| More than one sign-in service at once (for example, separate ones for students and staff) | No | One SAML or one OIDC connection per site. Most campuses use one service for everyone |
| Sign-in started from the campus portal ("IdP-initiated") | No | Turned off for safety. A portal tile should link to `https://your-address/` instead, which starts the sign-in from Hicsum |
| Usernames and passwords kept in Hicsum | Yes | Always available for administrators. Can be kept for everyone or limited to administrators (`LOCAL_LOGIN`) |

**What has been tested:** the sign-in flow for both SAML and OIDC has
automated tests (account matching, student roster linking, domain and group
checks, administrator roles, refusals). It has **not yet been tried with a
live campus sign-in service.** Your first connection should be on a test site
or with a few volunteers before you announce it. Please
[tell us how it went](../SUPPORT.md), whichever service you use.

## Step 1: Find out which one your campus uses

You don't have to know the technology. Ask your IT office (at Columbus State
University, UITS) the questions in the checklist at the end of this guide, or
use what you already know:

| If your campus… | Most likely use | Why |
|---|---|---|
| Signs in to Microsoft 365, Outlook or Teams with your campus account | **Microsoft Entra ID**. Either works; **SAML** is usually simpler if you want the student ID sent | Adding a student ID or employee ID to an OIDC sign-in in Entra takes extra setup; in SAML it's a few clicks |
| Shows a Shibboleth or "InCommon" sign-in page, or is a research university | **SAML** (Shibboleth) | Shibboleth speaks SAML. Newer versions also speak OIDC, but SAML is what most campus Shibboleth teams expect |
| Uses Okta | Either. **OIDC** is quickest | Okta can add custom fields to both |
| Uses Google Workspace accounts for everyone | **SAML** | Google's "custom SAML app" can send extra fields; Google OIDC sends only name and email |
| Uses Microsoft ADFS on campus servers | **SAML** | |
| Has a CAS sign-in page ("Central Authentication Service") | **SAML** or **OIDC**, whichever your CAS team prefers | CAS servers usually support both alongside CAS |
| Don't know | Ask IT: "Can you register a SAML 2.0 or OpenID Connect application?" | Nearly every campus can do at least one |

> **Columbus State University and other USG institutions:** we haven't
> confirmed which sign-in service CSU uses or which kind of registration UITS
> prefers. Ask UITS before you start. Don't assume the answer for one USG
> institution holds for another.

## Step 2: What Hicsum needs to receive

Whichever method you use, the sign-in service sends Hicsum a few facts about
each person (called **attributes** in SAML and **claims** in OIDC). Hicsum
already recognizes the usual names for each one from Shibboleth, Entra ID,
ADFS, Okta and Google, so in most cases nobody has to type a name in.

| What | Needed? | Why | Common names |
|---|---|---|---|
| **Email address** | **Required** | Finds the person's sections and their roster entry. Sign-in is refused without it | `mail`, `email`, the Microsoft `emailaddress` claim, `upn` |
| **A permanent ID that's never reused** | **Required for SAML; automatic in OIDC** | Recognizes a returning person even if their email changes | SAML: `eduPersonPrincipalName`, `subject-id`, Entra's `objectidentifier`, or a *persistent* NameID. OIDC: `sub` (always sent) |
| First and last name | Recommended | Shown on screens and reports | `givenName` and `sn`, `given_name` and `family_name`, or a display name |
| **Student ID** | Recommended | Connects a student to their roster entry when their sign-in email differs from the one on the roster | Varies by campus. Ask for the ID your rosters use (for example the Banner ID, or the LMS "OrgDefinedId") and set `SSO_ATTR_STUDENT_ID` to the name IT gives you |
| Groups or affiliation | Optional | Only if you want to limit who may sign in (`SSO_ALLOWED_GROUPS`) or make a group administrators (`SSO_ADMIN_GROUPS`) | `eduPersonAffiliation` (values like `student`, `faculty`), `groups`, `memberOf`, `roles` |

Hicsum doesn't need, and shouldn't be sent: Social Security numbers, birth
dates, addresses, phone numbers, or any financial aid, health or
accommodation details. Ask IT to release only what's in the table.

**How people are matched:**

- **Instructors** are matched by email to the instructors listed on each
  section (from the roster file or what an administrator entered).
- **Students** are matched to their roster entry by email, or by student ID
  if the sign-in service sends one. Once matched, they can check in and (if
  the instructor allows it) see their own record.
- Someone who matches nobody still gets an account (so a new instructor can
  sign in before the registrar's feed catches up) but sees no sections.
  Leave this on: `SSO_AUTO_CREATE_USERS=false` also stops every student who
  doesn't have an account yet, which is nearly all of them.
- **Administrator accounts are never taken over by email.** If an
  administrator wants to use campus sign-in too, see
  [Troubleshooting](#troubleshooting).

## Step 3: Hand IT the registration details

In everything below, replace `your-address` with your site's real address,
such as `hicsum.example.edu`. These addresses only work once SSO is switched
on in Step 4. You can still send them to IT first; they don't need to visit
them to register.

### If you're using OpenID Connect

Send IT:

| Item | Value |
|---|---|
| Application type | Web application, confidential client (has a client secret) |
| Redirect URI (also called callback or reply URL) | `https://your-address/sso/oidc/campus/login/callback/` |
| Sign-in URL / initiate login URI (if they ask) | `https://your-address/accounts/login/` |
| Scopes | `openid email profile` |
| Grant type | Authorization code (Hicsum also uses PKCE) |
| Claims needed | `email`, `given_name`, `family_name`; the student ID claim if you want it; a groups claim only if you'll use groups |

Ask IT to send back:

1. The **issuer URL** (sometimes "authority" or "discovery URL"; Hicsum adds
   `/.well-known/openid-configuration` to it). For Entra ID it looks like
   `https://login.microsoftonline.com/<tenant-id>/v2.0`.
2. The **client ID** (Entra calls it "Application (client) ID").
3. The **client secret**, sent securely (not in plain email), and **the date
   it expires**. Put that date on your calendar: sign-in stops working the
   day it expires.
4. The exact name of the **student ID claim**, if any.

### If you're using SAML

Hicsum publishes its details (its "service provider metadata") at:

`https://your-address/sso/saml/campus/metadata/`

Many IT teams can register Hicsum from that address alone. If they'd rather
type the values in:

| Item | Value |
|---|---|
| Entity ID (Identifier, Audience) | `https://your-address/sso/saml/campus/metadata/` |
| Assertion Consumer Service (ACS) URL (Reply URL), HTTP-POST | `https://your-address/sso/saml/campus/acs/` |
| Single logout URL (optional) | `https://your-address/sso/saml/campus/sls/` |
| Sign-on URL (if they ask) | `https://your-address/accounts/login/` |
| NameID format | Persistent if available. If they can only send email or "unspecified", be sure they release a permanent ID attribute (Step 2) |
| Signing | Hicsum requires the assertion to be signed (the usual default) |
| Attributes | Email, given name, surname, a permanent ID; the student ID if wanted; affiliation or groups only if you'll use them |

Ask IT to send back:

1. Their **entity ID** (the sign-in service's own identifier).
2. Their **metadata URL** (best: their certificate updates on its own), or
   else their **sign-on URL** and **signing certificate**.
3. The exact names of any attributes that aren't on the usual list,
   especially the **student ID**.

Notes for IT, by service:

- **Shibboleth / InCommon:** Shibboleth usually wants to encrypt what it sends,
  and needs a certificate from Hicsum to do that. Make one before you send
  the metadata (see "Hicsum's own certificate" in Step 4). Hicsum's metadata
  says it is valid for only two days; if Shibboleth will load a saved copy
  rather than the live address, IT should remove the `validUntil` line from
  that copy or enter the values by hand, or Shibboleth will drop it as
  expired. Registering in the InCommon federation is not needed for a
  campus-only site; the campus identity team adds it directly.
- **Microsoft Entra ID (SAML):** create an Enterprise application ("Create
  your own application", non-gallery), choose SAML, and enter the Entity ID
  and Reply URL above. Entra's default claims already cover email, names and
  a permanent ID (`objectidentifier`). Add the student ID under *Attributes &
  Claims* if wanted. Assign the users or groups who may sign in (or turn off
  "Assignment required").
- **Microsoft Entra ID (OIDC):** create an App registration, platform "Web",
  with the redirect URI above. Add the optional `email`, `given_name` and
  `family_name` claims to the ID token, and grant consent for the
  `openid email profile` permissions.
- **Groups in Entra ID** are sent as long ID strings (GUIDs), not names, unless
  IT changes that. Use the ID strings in `SSO_ALLOWED_GROUPS` and
  `SSO_ADMIN_GROUPS`.
- **Google Workspace:** use a "custom SAML app". Map Primary email, First
  name and Last name; Google doesn't send a separate permanent ID, so the
  email (NameID) is used instead.

## Step 4: Turn it on in Hicsum

Add these to your settings file (`.env` in the [Docker install](install/linux-docker.md)),
then restart (`sudo docker compose up -d`).

### For OpenID Connect

```ini
SSO_PROTOCOL=oidc
SSO_OIDC_ISSUER=https://login.microsoftonline.com/<tenant-id>/v2.0
SSO_OIDC_CLIENT_ID=<client ID from IT>
SSO_OIDC_CLIENT_SECRET=<client secret from IT>
SSO_ALLOWED_EMAIL_DOMAINS=example.edu
```

To keep the secret out of the settings file, put it in a file and use
`SSO_OIDC_CLIENT_SECRET_FILE=/data/secrets/oidc-secret` instead (`data/` on
the server is `/data` inside the container; make the file readable by user
1000, which Hicsum runs as: `sudo chown 1000:1000 data/secrets/oidc-secret`).

### For SAML

```ini
SSO_PROTOCOL=saml
SSO_SAML_IDP_ENTITY_ID=<IT's entity ID>
SSO_SAML_IDP_METADATA_URL=<IT's metadata URL>
SSO_ALLOWED_EMAIL_DOMAINS=example.edu
```

If IT can't give you a metadata URL, use their sign-on URL and certificate
instead of `SSO_SAML_IDP_METADATA_URL`:

```ini
SSO_SAML_IDP_SSO_URL=<IT's sign-on URL>
SSO_SAML_IDP_CERT_FILE=/data/secrets/idp-certificate.pem
```

**Hicsum's own certificate** (needed if IT wants to encrypt what they send,
as Shibboleth usually does, or wants Hicsum's requests signed). On the
server, in the Hicsum folder:

```bash
sudo mkdir -p data/secrets
sudo openssl req -x509 -newkey rsa:3072 -nodes -days 3650 -subj "/CN=your-address" \
  -keyout data/secrets/sp-key.pem -out data/secrets/sp-cert.pem
sudo chown -R 1000:1000 data/secrets   # the user Hicsum runs as in the container
sudo chmod 600 data/secrets/sp-key.pem
```

```ini
SSO_SAML_SP_CERT_FILE=/data/secrets/sp-cert.pem
SSO_SAML_SP_KEY_FILE=/data/secrets/sp-key.pem
```

Restart, then send IT the metadata address again: it now includes the
certificate. Never send anyone `sp-key.pem`.

### Settings for every campus

| Setting | What it does | Typical value |
|---|---|---|
| `SSO_ALLOWED_EMAIL_DOMAINS` | **Required.** Only these email domains may sign in. Subdomains count: `example.edu` also allows `students.example.edu`. List student and staff domains if they differ | `example.edu` |
| `SSO_ATTR_STUDENT_ID` | The attribute or claim name that carries the student ID | the name IT gives you |
| `SSO_BUTTON_LABEL` | Words on the sign-in button | `Sign in with your CampusName account` |
| `LOCAL_LOGIN` | `everyone` (default) shows the username and password form too; `admins-only` shows only the campus button, with a small link for administrators to the password sign-in at `/admin/`, and refuses passwords from anyone who isn't an administrator | `admins-only` once SSO works |
| `SSO_ALLOWED_GROUPS` | If set, only people with one of these group or affiliation values may sign in | `faculty,staff,student` |
| `SSO_ADMIN_GROUPS` | People in one of these groups become Hicsum administrators (checked at every sign-in). Leave empty to manage administrators by hand | the group IT gives you |
| `SSO_AUTO_CREATE_USERS` | Make an account at first sign-in for anyone who doesn't have one yet. Students get theirs this way, so turning it off locks them out | `true` (default) |
| `SSO_OIDC_REQUIRE_EMAIL_VERIFIED` | OIDC only: refuse sign-ins that don't say the email is verified | `false` (default) |

If your campus uses unusual names for email, names or IDs, override the list
Hicsum looks for with a comma-separated setting: `SSO_ATTR_EMAIL`,
`SSO_ATTR_FIRST_NAME`, `SSO_ATTR_LAST_NAME`, `SSO_ATTR_UID`,
`SSO_ATTR_EMPLOYEE_ID`, `SSO_ATTR_GROUPS`. The defaults are in
`config/sso.py`. Less common settings (`SSO_SAML_SP_ENTITY_ID`,
`SSO_SAML_WANT_MESSAGE_SIGNED`, `SSO_SAML_WANT_ASSERTION_ENCRYPTED`,
`SSO_OIDC_SCOPES`, `SSO_OIDC_TOKEN_AUTH_METHOD`, `SSO_LINK_STAFF_BY_EMAIL`,
`SSO_LINK_SUPERUSERS`) are described there too.

**Keep a way in.** The first administrator account (`admin`) always signs in
with its password at `https://your-address/admin/`, even with
`LOCAL_LOGIN=admins-only`. Keep that password somewhere safe in case campus
sign-in is ever down.

## Step 5: Test it

1. Open `https://your-address/` in a private browser window and choose the
   campus sign-in button. You should land back in Hicsum, signed in.
2. Sign in as an instructor who is on a section: they should see it.
3. Sign in as a student on a roster (a volunteer, or a test account from
   IT): they should see the class, and a check-in should work.
4. Try an account from outside your email domain, if IT has one: it should be
   refused with a clear message.
5. When all of that works, set `LOCAL_LOGIN=admins-only` if you don't want
   anyone else using passwords.

## Troubleshooting

| You see | Likely cause | Fix |
|---|---|---|
| IT's page says the redirect URI or reply URL doesn't match | The address registered differs from the one Hicsum sent, often `http` instead of `https` | Check `DJANGO_BEHIND_HTTPS_PROXY=true` if HTTPS is handled by Caddy or another proxy, and that IT registered the exact address, trailing `/` included |
| "Campus sign-in did not send your email address" | Email isn't released, or is under a name Hicsum doesn't know | Ask IT to release it, or set `SSO_ATTR_EMAIL` to their name for it |
| "This email address can't sign in here" | The person's domain isn't in `SSO_ALLOWED_EMAIL_DOMAINS` | Add it (for example a separate student domain) |
| "This is an administrator account" | The email belongs to a Hicsum administrator, which isn't connected automatically | Easiest: set `SSO_LINK_STAFF_BY_EMAIL=true`, restart, have them sign in once, then set it back and restart. (Superuser accounts also need `SSO_LINK_SUPERUSERS=true`, which we don't recommend: keep the first `admin` account password-only) |
| A student signs in but sees no classes | No roster entry matched their email or student ID | Check the roster's email and ID for them, and that `SSO_ATTR_STUDENT_ID` names the right attribute |
| "Campus sign-in didn't finish" | Anything else: certificate, clock, signing or configuration | Look in the log for "Campus sign-in failed" (`sudo docker compose logs app`) and send that line to IT |
| The site won't start after adding SSO settings | A required setting is missing | The log names it (for example "SSO_PROTOCOL=oidc also needs: SSO_OIDC_CLIENT_SECRET") |

## What to ask your IT office

Copy this into an email or ticket. Fill in your site's address first.

> We're setting up Hicsum, an attendance tracker, at `https://your-address/`,
> and would like students and instructors to sign in with their campus
> accounts. Could you:
>
> - [ ] Tell us whether you'd register it as **SAML 2.0** or **OpenID
>       Connect**, and which sign-in service it would use (for example
>       Microsoft Entra ID, Shibboleth, Okta).
> - [ ] Register it using the details below (SAML: metadata at
>       `https://your-address/sso/saml/campus/metadata/`; OIDC: redirect URI
>       `https://your-address/sso/oidc/campus/login/callback/`).
> - [ ] Release only: **email**, **first and last name**, a **permanent ID
>       that's never reused**, and, if possible, the **student ID** our
>       rosters use (please tell us the attribute or claim name).
> - [ ] Allow all students, faculty and teaching assistants who will use it
>       (or tell us which group to restrict to).
> - [ ] Send back: for SAML, your entity ID and metadata URL; for OIDC, the
>       issuer URL, client ID, and client secret (securely) with its expiry
>       date.
> - [ ] Tell us whether you need Hicsum to have its own certificate for
>       encryption or signed requests.
> - [ ] Give us a test student account, or let us test with a few
>       volunteers, before we announce it.
> - [ ] Tell us who to contact if sign-in breaks, and when your signing
>       certificates or our secret are due to change.

Also involve your **information security office**: they will want to know
which attributes are released, and where Hicsum is hosted
([security](security.md)). At Columbus State University, a new application
also needs an approved CARF with Legal Affairs before use
([adopting Hicsum](adopting.md)).
