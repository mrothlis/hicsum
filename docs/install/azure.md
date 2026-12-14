# Install Hicsum on Microsoft Azure

There are two good ways to run Hicsum in Azure.

| Way | Choose it when | Guide |
|---|---|---|
| **An Azure virtual machine** running Ubuntu | You want the most tested path, with built-in backups, checks and updates, and the registrar's nightly roster files | Create the VM below, then follow the [Linux server with Docker](linux-docker.md) guide |
| **Azure Container Apps** with Azure Database for PostgreSQL | You'd rather not manage a server: Azure runs the app and the database | [This guide, from step 1](#1-before-you-start) |

> **Testing status.** The Container Apps steps use Azure's documented
> commands, and the Hicsum container they deploy is tested the way Container
> Apps runs it (settings only from the environment, the database elsewhere,
> health check at `/healthz`, target port 8000). The commands have **not
> yet been run on a real Azure account**. Try them in a test subscription
> first and report anything that differs on the project's GitHub page.

Azure charges for what these create (the database, the app, the container
registry). Check the [Azure pricing calculator](https://azure.microsoft.com/pricing/calculator/)
and your institution's approval process for cloud services first. Hicsum
holds confidential student records: choose a region and subscription your
security office has approved for confidential student data.

## The virtual machine way

1. In the [Azure portal](https://portal.azure.com), choose **Create a
   resource**, then **Virtual machine**.
2. **Image**: Ubuntu Server 24.04 LTS. **Size**: one with 2 vCPUs and 4 GiB
   or 8 GiB of memory (a B2s or B2ms). **Authentication**: SSH public key or
   password, as your IT department prefers.
3. **Inbound ports**: allow **HTTP (80)**, **HTTPS (443)** and **SSH (22)**.
   Then, under **Networking** after it's created, limit SSH to your
   office's address.
4. After it's created, open the VM's page and note its **Public IP
   address**. Ask IT to point your web address at it (or, under
   **Configuration**, set a **DNS name label** to get an address like
   `hicsum-example.eastus.cloudapp.azure.com`).
5. Follow the [Linux server with Docker](linux-docker.md) guide from Part 1,
   using that address. Choose HTTPS `automatic` in Part 5.

For a database run by Azure instead of on the VM, create an Azure Database
for PostgreSQL (step 3 below) and see
[Databases](databases.md#postgresql).

## 1. Before you start

You need:

- An Azure **subscription** where you may create resources (ask IT; many
  institutions have one for departments), and the **Contributor** role on it or
  on a resource group.
- Nothing installed on your computer: every command runs in **Azure Cloud
  Shell**, a command window in your browser.

One difference from the server installs: Container Apps has no folder for
the registrar's nightly roster files, so **instructors upload their own
rosters** ([Rosters](../rosters.md)). Everything else works the same.

## 2. Open Cloud Shell and choose names

1. Sign in to the [Azure portal](https://portal.azure.com).
2. Choose the **Cloud Shell** button (a `>_` symbol) at the top of the page.
   If asked, choose **Bash**, and **No storage account required** (or let it
   create one).
3. Paste these lines and press **Enter**. Change `eastus` to the Azure
   region your IT department uses, and `America/New_York` to your time zone.
   The others are made up for you, with random parts where Azure needs
   unique names.

   ```bash
   RG=hicsum
   LOCATION=eastus
   TZ_NAME=America/New_York
   SUFFIX=$RANDOM$RANDOM
   DB_SERVER=hicsum-db-$SUFFIX
   ACR=hicsum$SUFFIX
   DB_PASSWORD=$(openssl rand -hex 16)
   SECRET_KEY=$(openssl rand -hex 32)
   ADMIN_USER=itadmin
   ADMIN_PASSWORD=$(openssl rand -base64 18)
   echo "Admin login: $ADMIN_USER / $ADMIN_PASSWORD"
   ```

   **Copy the admin login it prints somewhere safe now.** These names only
   last while this Cloud Shell window is open. If it closes before you
   finish, see [If Cloud Shell closed](#if-cloud-shell-closed).

## 3. Create the database

```bash
az group create --name $RG --location $LOCATION
az postgres flexible-server create --resource-group $RG --name $DB_SERVER --location $LOCATION \
  --admin-user hicsum --admin-password $DB_PASSWORD --version 16 \
  --tier Burstable --sku-name Standard_B1ms --storage-size 32 \
  --backup-retention 14 --public-access 0.0.0.0 --high-availability Disabled --yes
az postgres flexible-server db create --resource-group $RG --server-name $DB_SERVER --database-name hicsum
```

This takes 5 to 10 minutes. **You should see** JSON text ending with the
database's details and no `ERROR` line. `--public-access 0.0.0.0` lets
services inside Azure (only) connect; the database still needs the password.

> **Using Azure SQL Database instead?** Create it in the portal (an empty
> database and a SQL login), write its address as in
> [Databases](databases.md#microsoft-sql-server-and-azure-sql), and in step 4
> add `--build-arg DATABASE_DRIVERS=sqlserver` to the `az acr build` line.

## 4. Build Hicsum in Azure

```bash
git clone https://github.com/mrothlis/hicsum.git
cd hicsum
az acr create --resource-group $RG --name $ACR --sku Basic --admin-enabled true
TAG=$(date +%Y%m%d%H%M)
az acr build --registry $ACR --image hicsum:$TAG .
```

`az acr build` sends the code to Azure, which builds it from the project's
`Dockerfile` (no Docker needed on your side). It takes 3 to 6 minutes. **You
should see** `Run ID: ... was successful`.

## 5. Start it

```bash
az containerapp env create --name hicsum-env --resource-group $RG --location $LOCATION
DATABASE_URL="postgres://hicsum:$DB_PASSWORD@$DB_SERVER.postgres.database.azure.com:5432/hicsum?sslmode=require"
az containerapp create --name hicsum --resource-group $RG --environment hicsum-env \
  --image $ACR.azurecr.io/hicsum:$TAG --registry-server $ACR.azurecr.io \
  --target-port 8000 --ingress external --min-replicas 1 --max-replicas 1 \
  --cpu 1 --memory 2Gi \
  --secrets django-secret-key=$SECRET_KEY database-url="$DATABASE_URL" admin-password="$ADMIN_PASSWORD" \
  --env-vars DJANGO_SECRET_KEY=secretref:django-secret-key DATABASE_URL=secretref:database-url \
    DJANGO_SUPERUSER_USERNAME=$ADMIN_USER DJANGO_SUPERUSER_PASSWORD=secretref:admin-password \
    DJANGO_BEHIND_HTTPS_PROXY=true DJANGO_SSL_REDIRECT=true TIME_ZONE=$TZ_NAME \
    DJANGO_ALLOWED_HOSTS=localhost
```

`--min-replicas 1` keeps one copy always running, so the first check-in of
the morning doesn't wait for the app to start.

Now tell Hicsum its own address:

```bash
FQDN=$(az containerapp show --name hicsum --resource-group $RG --query properties.configuration.ingress.fqdn -o tsv)
az containerapp update --name hicsum --resource-group $RG \
  --set-env-vars DJANGO_ALLOWED_HOSTS=$FQDN DJANGO_CSRF_TRUSTED_ORIGINS=https://$FQDN HICSUM_SITE_URL=https://$FQDN
echo "Hicsum: https://$FQDN"
```

**You should see** an address like
`https://hicsum.happyhill-1234abcd.eastus.azurecontainerapps.io`. Open it:
**you should see** the Hicsum sign-in page, with a padlock (Azure provides
HTTPS). Open that address followed by `/healthz`; **you should see** `ok`.

Sign in with the admin login from step 2. Then remove the admin password
from the settings; it's no longer needed:

```bash
az containerapp update --name hicsum --resource-group $RG --remove-env-vars DJANGO_SUPERUSER_PASSWORD
```

Hicsum creates or updates the database tables each time it starts.

## 6. Use your own web address

1. In the portal, open the **hicsum** container app, then **Custom
   domains**, **Add custom domain**, with **Managed certificate**.
2. Enter your address (such as `attendance.example.edu`). Azure shows two
   DNS records (a CNAME and a TXT record); ask whoever runs your DNS
   to add them, then choose **Validate** and **Add**. Azure issues and
   renews the certificate.
3. Tell Hicsum the new address (keep the Azure one too). The QR code on the
   projector uses `HICSUM_SITE_URL`:

   ```bash
   az containerapp update --name hicsum --resource-group $RG \
     --set-env-vars DJANGO_ALLOWED_HOSTS=attendance.example.edu,$FQDN \
       DJANGO_CSRF_TRUSTED_ORIGINS=https://attendance.example.edu,https://$FQDN \
       HICSUM_SITE_URL=https://attendance.example.edu
   ```

## 7. Set it up for your institution

Follow **[Set up Hicsum for your institution](set-up.md)** (skip its step 1:
your admin login exists). Where it says `python manage.py`, see
[Running a command](#running-a-command); where it says to change a
setting, see [Changing a setting](#changing-a-setting).

### Running a command

```bash
az containerapp exec --name hicsum --resource-group $RG --command "python manage.py send_absence_alerts --dry-run"
```

Put the whole command in the quotes. Commands that ask questions (such as
`createsuperuser`) work too: answer them in Cloud Shell.

### Changing a setting

```bash
az containerapp update --name hicsum --resource-group $RG --set-env-vars SETTING=value
```

For a secret value (passwords, the SSO client secret), store it as a secret
and point the setting at it:

```bash
az containerapp secret set --name hicsum --resource-group $RG --secrets sso-client-secret=THE-SECRET
az containerapp update --name hicsum --resource-group $RG --set-env-vars SSO_OIDC_CLIENT_SECRET=secretref:sso-client-secret
```

Each update restarts Hicsum with the new settings (about a minute; avoid
class hours).

## 8. The nightly jobs

Add a job that runs Hicsum's nightly jobs once a night: absence alert emails
(if turned on), clearing "one check-in per phone" records, and the retention
purge (if set). The time is in UTC: `30 7 * * *` is 2:30 AM Eastern Standard
Time.

```bash
IMAGE=$(az containerapp show --name hicsum --resource-group $RG --query "properties.template.containers[0].image" -o tsv)
az containerapp job create --name hicsum-nightly --resource-group $RG --environment hicsum-env \
  --trigger-type Schedule --cron-expression "30 7 * * *" --replica-timeout 3600 \
  --image $IMAGE --registry-server $ACR.azurecr.io --cpu 0.5 --memory 1Gi \
  --secrets django-secret-key=$SECRET_KEY database-url="$DATABASE_URL" \
  --env-vars DJANGO_SECRET_KEY=secretref:django-secret-key DATABASE_URL=secretref:database-url \
    TIME_ZONE=$TZ_NAME RUN_MIGRATIONS=false \
  --args python manage.py run_nightly
```

**The job needs the same record and email settings as the app.** Whenever
you set `RETENTION_DAYS_AFTER_TERM`, `ABSENCE_EMAILS`,
`ABSENCE_EMAILS_TO_ADVISORS`, `HICSUM_SITE_URL` or any `EMAIL_*` setting on
the app, set it on the job too:

```bash
az containerapp job update --name hicsum-nightly --resource-group $RG --set-env-vars SETTING=value
```

To run it now and see what it did: `az containerapp job start --name
hicsum-nightly --resource-group $RG`, then **Execution history** on the
job's page in the portal.

## 9. Backups

Azure backs up the database every day and keeps 14 days
(`--backup-retention 14` above; up to 35). To restore, open the database
server in the portal and choose **Restore**, which creates a copy at the
time you pick; then point `DATABASE_URL` at the copy. Keep a copy of your
secrets (step 2) in your institution's password vault. Backups hold
student records too: keep the retention no longer than your records
schedule allows.

## 9a. Security settings for this setup

Most of the hardening is already in place:

- **Encrypted data.** Azure encrypts the database and its backups at rest,
  and the `sslmode=require` in step 5 encrypts the connection to it.
- **The app runs as an ordinary user** inside its container, not as an
  administrator.
- **Logs.** Everything Hicsum writes, including its audit trail (every
  attendance change, report view and download), goes to the Log Analytics
  workspace that `az containerapp env create` set up. Open the container
  app in the portal, then **Monitoring, Logs**. Your security office can
  forward that workspace to their log system. For one JSON object per line,
  add `LOG_FORMAT=json` ([Changing a setting](#changing-a-setting)).
- **Secrets** live in the container app's secret store, not in the image.

Once everything works over HTTPS, turn on **HSTS**, so browsers refuse plain
HTTP to this address. Start small, then raise it to `31536000` (a year)
after a week with no problems:

```bash
az containerapp update --name hicsum --resource-group $RG --set-env-vars DJANGO_HSTS_SECONDS=3600
```

## 9b. Absence alert emails (optional)

Ask IT for a mail relay that accepts **port 587 with a login** (cloud
platforms block port 25): your institution relay, Microsoft 365 or Google
Workspace SMTP relay, or similar, plus an approved sender address. Put its
details in these variables (change the values to yours):

```bash
EMAIL_VARS="ABSENCE_EMAILS=true EMAIL_HOST=smtp.example.edu EMAIL_PORT=587 EMAIL_USE_TLS=true EMAIL_HOST_USER=svc-attendance DEFAULT_FROM_EMAIL=attendance-noreply@example.edu"
EMAIL_PASSWORD='the-password-IT-gave-you'
```

Give them to the app and the nightly job (which sends the emails), with the
password as a secret:

```bash
az containerapp secret set --name hicsum --resource-group $RG --secrets email-password="$EMAIL_PASSWORD"
az containerapp update --name hicsum --resource-group $RG --set-env-vars $EMAIL_VARS EMAIL_HOST_PASSWORD=secretref:email-password
az containerapp job secret set --name hicsum-nightly --resource-group $RG --secrets email-password="$EMAIL_PASSWORD"
az containerapp job update --name hicsum-nightly --resource-group $RG --set-env-vars $EMAIL_VARS EMAIL_HOST_PASSWORD=secretref:email-password
```

Each instructor then turns alerts on for their own section.

## 10. Updating

Pick a time with no classes. In Cloud Shell, from the `hicsum` folder (run
step 2's lines again first if Cloud Shell was closed, keeping the same `RG`
and `ACR`):

```bash
git pull
TAG=$(date +%Y%m%d%H%M)
az acr build --registry $ACR --image hicsum:$TAG .
az containerapp update --name hicsum --resource-group $RG --image $ACR.azurecr.io/hicsum:$TAG
az containerapp job update --name hicsum-nightly --resource-group $RG --image $ACR.azurecr.io/hicsum:$TAG
```

Database changes apply when the new version starts.

## If Cloud Shell closed

The values from step 2 are gone, but everything you created stays. Set the
names again from what exists:

```bash
RG=hicsum
ACR=$(az acr list --resource-group $RG --query "[0].name" -o tsv)
DB_SERVER=$(az postgres flexible-server list --resource-group $RG --query "[0].name" -o tsv)
FQDN=$(az containerapp show --name hicsum --resource-group $RG --query properties.configuration.ingress.fqdn -o tsv)
```

`SECRET_KEY` and `DATABASE_URL` are stored in the container app's secrets:
`az containerapp secret show --name hicsum --resource-group $RG --secret-name database-url`.

## Troubleshooting

| Problem | What to do |
|---|---|
| See Hicsum's log | `az containerapp logs show --name hicsum --resource-group $RG --tail 50` |
| A name is already taken | `DB_SERVER` and `ACR` must be unique in all of Azure. Set `SUFFIX` again and redo from that step. |
| "Bad Request (400)" | `DJANGO_ALLOWED_HOSTS` doesn't include the address you used (step 5 or 6). |
| The QR code opens the Azure address, not yours | Set `HICSUM_SITE_URL` (step 6). |
| `healthz` says `database unavailable`, or the log says `could not connect` | Check `DATABASE_URL` (step 5) and that the database server's **Networking** page allows "Azure services". |
| Log says `DJANGO_SECRET_KEY` | A secret is missing; repeat the `az containerapp create` line's `--secrets` with `az containerapp secret set`. |

## Removing it

This deletes everything created above, including the database and its
backups. Keep an export first if your retention schedule requires the
records.

```bash
az group delete --name hicsum --yes
```
