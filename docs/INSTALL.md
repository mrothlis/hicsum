# Install Hicsum: choose your setup

Hicsum runs on whatever your IT department already supports. Pick the row
that matches it, then follow that guide from top to bottom. Each one is
written for someone with little systems experience: every command is spelled
out, with what you should see after it.

> **New to these words?** [Docker](glossary.md#docker),
> [virtual machine](glossary.md#virtual-machine-vm), [SIS](glossary.md#sis),
> [LMS](glossary.md#lms), [SSO](glossary.md#sso) and the rest are explained
> in plain language in the [glossary](glossary.md). Deciding whether to
> adopt Hicsum at all? Start with [For decision makers](adopting.md).
> Just want to look at it first? [Try it on your own computer](try-it-docker.md)
> with fictional data.

## 1. Where will it run?

| Your IT department runs… | Guide | Tested by the project |
|---|---|---|
| **Linux virtual machines** (any cloud or on-premises VM) | **[Linux server with Docker](install/linux-docker.md)**: recommended. One helper command (`hicsum.sh`) does setup, HTTPS, backups and updates. | Yes, automatically on every change: the guide's commands run on a fresh Ubuntu 24.04 machine, including HTTPS, backup and restore |
| Linux, but Docker isn't allowed | [Linux server without Docker](install/linux-service.md): Python, systemd and nginx | Yes, automatically on every change on a fresh Ubuntu 24.04 machine, including the nightly job, backup, restore and removal |
| **Windows Server and IIS** | [Windows Server with IIS](install/windows-iis.md) | Yes, automatically when the Windows files change and every week, on Windows Server 2022 (with SQL Server) and 2025 (with SQLite): install, IIS, sign-in, the nightly task and an update and removal, all passing. Not yet on an institution-managed server |
| **Microsoft Azure** | [Azure](install/azure.md): Container Apps, or an Azure VM with the Linux guide | VM route yes (it is the Linux guide). Container settings yes (simulated); not yet on a real Azure account |
| **Amazon Web Services** | [AWS](install/aws.md): a Lightsail or EC2 VM with the Linux guide, or ECS Express Mode | VM route yes (it is the Linux guide). Container settings yes (simulated); ECS not yet on a real account |
| **Google Cloud** | [Google Cloud](install/google-cloud.md): Cloud Run, or a VM with the Linux guide | VM route yes (it is the Linux guide). Container settings yes (simulated); not yet on a real account |
| Kubernetes, OpenShift or another container platform | [Administration reference: your own container platform](admin-reference.md#your-own-container-platform) | Container image yes, including read-only and random-user containers |
| Just want to look on your own PC or Mac | [Try it with Docker Desktop](try-it-docker.md), or on a Windows PC [without Docker or IIS](install/windows-iis.md#appendix-try-it-on-a-windows-10-or-11-pc-no-iis-no-docker) | Docker yes; the Windows PC appendix is not run automatically |

"Simulated" means the project's automated tests start the container the way
that platform does (its port setting, a read-only file system, an unknown
user, a database run elsewhere), not that it was deployed to that cloud. Each
guide has a "What has been tested" note with the details.

If you're unsure, ask IT for **an Ubuntu Server 24.04 virtual machine** and use
the first guide. Every cloud and every on-premises virtualization platform can
provide one, and it is the path the project tests most.

## 2. Which database?

| Database | Use it when | Guide |
|---|---|---|
| **PostgreSQL** (included) | You have no preference. The Linux guides install it for you. | Nothing extra to do |
| PostgreSQL run by IT, or a cloud one | IT or the cloud provides it | [Databases](install/databases.md#postgresql) |
| **Microsoft SQL Server** or Azure SQL | Your institution standardizes on SQL Server, often with Windows | [Databases](install/databases.md#microsoft-sql-server-and-azure-sql) |
| MySQL or MariaDB | Your institution standardizes on MySQL | [Databases](install/databases.md#mysql-and-mariadb) |

PostgreSQL, Microsoft SQL Server 2022 and MySQL 8.4 each pass the full test
suite automatically on every change. MariaDB uses the MySQL driver but has not
been tested separately. SQLite, used when no database is set, is for trials
and very small pilots only.

## 3. After it is running

Every setup then continues the same way: your institution's name, terms and
sections, rosters, instructors, single sign-on, absence alert emails, record
retention and the go-live checklist. The Linux-with-Docker guide links to
these steps at the right moment; every guide ends at
**[Set up Hicsum for your institution](install/set-up.md)**.

- Single sign-on (SAML 2.0 such as Shibboleth or ADFS, or OpenID
  Connect such as Microsoft Entra ID, Okta or Google), which students need to
  check in themselves: **[Single sign-on](single-sign-on.md)**. Send your
  identity team the request as soon as you know the site's address:
  registering a new application with them often takes days.
- Rosters, from instructors' LMS exports or nightly files from the registrar:
  **[Rosters](rosters.md)**.
- Your LMS: today, a gradebook file for Brightspace (D2L) and others; LTI 1.3
  is planned and optional: **[LMS and LTI](lms-lti.md)**.
- Every setting and command: the
  **[Administration reference](admin-reference.md)**.

## What every setup needs

- A web address (DNS name) such as `attendance.example.edu` and an HTTPS
  certificate. Every guide explains how to get one. Students open it on their
  phones, often on cellular data, so it must be reachable from outside your
  internal network unless your institution decides otherwise.
- Single sign-on, if students will check in themselves. Without it,
  instructors can still take attendance by hand.
- Your institution's approvals for new software and hosting (security,
  accessibility, records, privacy and contract or purchasing review).
  Attendance records are confidential student records, so start
  these early: see [Offices to involve](adopting.md#offices-to-involve).
