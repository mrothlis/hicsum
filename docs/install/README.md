# Install: choose your setup

Pick where it will run, then follow one guide from top to bottom. If you're
unsure, ask IT for **an Ubuntu Server 24.04 virtual machine** and use the first
guide: every cloud and campus virtualization platform can provide one.

| Your IT department runs… | Guide | Status |
|---|---|---|
| **Linux virtual machines** (any campus, any cloud) | [Linux server with Docker](linux-docker.md) (recommended) | Written. Container build and start tested in CI; the guide itself not yet run end to end on a fresh server |
| Linux where Docker isn't allowed | Linux service: Python, systemd and nginx | Planned (milestone 3) |
| Windows Server | Windows Server with IIS | Planned (milestone 3) |
| Microsoft Azure | Azure Container Apps, or an Azure VM with the Linux guide | VM route: use the Linux guide. Container Apps guide planned |
| Amazon Web Services | A Lightsail or EC2 VM with the Linux guide, or ECS | VM route: use the Linux guide. ECS guide planned |
| Google Cloud | Cloud Run, or a VM with the Linux guide | VM route: use the Linux guide. Cloud Run guide planned |
| Kubernetes or another container platform | The container image (`Dockerfile`) and the [Administration reference](../admin-reference.md) | Image tested in CI |

## What matters on every host

- **Keep one copy always running.** On platforms that scale to zero (Cloud
  Run, Azure Container Apps), set the minimum to 1, or the first check-ins
  after a quiet period wait for the app to start.
- **Several copies are fine.** Check-in codes are computed from a shared
  secret, and sign-in throttling and check-in limits are kept in the database,
  so any copy can answer any request.
- **Run the nightly job** (`python manage.py run_nightly`) once a night with
  the host's scheduler, or use the Docker install's `jobs` container.
- **Set up campus sign-in early.** Students can only check in once
  [single sign-on](../single-sign-on.md) works, and registering a new
  application with your IT office's sign-in service (SAML or OpenID Connect)
  often takes days. Send them the request as soon as you know the site's
  address.
- **Student records stay in your account,** in a region your security office
  approves, with database backups encrypted.

## Microsoft 365, SharePoint and Teams

SharePoint can't host the tracker itself (it doesn't run server code). Put a
link to it on a SharePoint page or in a Teams channel, and use Entra ID for
sign-in ([single sign-on](../single-sign-on.md)). A Teams tab that shows the
tracker inside Teams is planned and needs testing.
