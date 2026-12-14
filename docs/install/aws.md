# Install Hicsum on Amazon Web Services (AWS)

There are two ways to run Hicsum on AWS. **Most institutions should use the
first.**

| Way | Choose it when | Guide |
|---|---|---|
| **A Lightsail or EC2 virtual machine** running Ubuntu (recommended) | Almost always. It is the most tested path, with built-in backups, checks and updates, the registrar's nightly roster files, and the lowest cost | Create the VM below, then follow the [Linux server with Docker](linux-docker.md) guide |
| **ECS Express Mode** with RDS for PostgreSQL | Your AWS team already runs containers on ECS and wants Hicsum the same way | [This guide, from step 1](#1-before-you-start) |

> **Testing status.** The virtual machine way *is* the Linux guide, whose
> helper the project's automated tests run on a fresh Ubuntu machine. The
> ECS Express Mode steps follow AWS's documented commands, and the Hicsum
> container is tested the way ECS runs it (settings only from the
> environment, database elsewhere, port 8000, `WEB_CONCURRENCY=2`, health
> check at `/healthz`). The ECS commands have **not yet been run on a real
> AWS account**. Try them in a test account first and report anything that
> differs on the project's GitHub page.
>
> (AWS App Runner, which used to be the simplest container option, no longer
> accepts new customers. ECS Express Mode replaces it.)

AWS charges for what these create. Check the
[AWS pricing calculator](https://calculator.aws/) and your institution's
approval process for cloud services first. Hicsum holds student education
records: use an account and region your security office has approved for
confidential student data.

## The virtual machine way

### Option 1: Lightsail (simplest)

1. Sign in to the [Lightsail console](https://lightsail.aws.amazon.com) and
   choose **Create instance**.
2. **Platform**: Linux/Unix. **Blueprint**: **OS Only**, then
   **Ubuntu 24.04 LTS**. **Plan**: the one with **4 GB** memory (2 GB works
   for a small pilot).
3. Name it `hicsum` and choose **Create instance**.
4. Open the instance, then the **Networking** tab:
   - Under **IPv4 Firewall**, choose **Add rule**, pick **HTTPS**, and save
     (HTTP and SSH are already there).
   - Choose **Attach static IP** so the address never changes. Note the
     address and ask IT to point your web address at it.
5. Choose **Connect using SSH** (it opens a terminal in your browser) and
   follow the [Linux server with Docker](linux-docker.md) guide from Part 2.

### Option 2: EC2

1. In the [EC2 console](https://console.aws.amazon.com/ec2/), choose
   **Launch instance**.
2. **Name**: `hicsum`. **Image**: **Ubuntu Server 24.04 LTS**. **Instance
   type**: `t3.medium` (2 vCPU, 4 GB). **Key pair**: create or pick one your
   IT department manages.
3. **Network settings**: tick **Allow SSH traffic** (from your institution's network
   only, if IT can tell you its range), **Allow HTTPS traffic** and **Allow
   HTTP traffic**.
4. **Storage**: 40 GB, encrypted. Choose **Launch instance**.
5. Under **Elastic IPs**, allocate one and associate it with the instance so
   the address never changes. Ask IT to point your web address at it.
6. Select the instance, choose **Connect**, then **EC2 Instance Connect**, and
   follow the [Linux server with Docker](linux-docker.md) guide from Part 2.

> **Want AWS to run the database?** The Linux guide includes PostgreSQL on
> the same server, which is simplest. To use **Amazon RDS for PostgreSQL**
> instead, create it in the same VPC, allow port 5432 from the server's
> security group, and follow
> [Databases: PostgreSQL](databases.md#postgresql).

## 1. Before you start

ECS Express Mode runs the Hicsum container for you and gives it an HTTPS
address with a load balancer. You need:

- An AWS account where you can create IAM roles, ECR repositories, RDS
  databases and ECS services (ask IT for **AdministratorAccess** in a test
  account, or the specific permissions).
- An account whose **default VPC** still exists, with public subnets in at
  least two availability zones. (Ask IT if you're not sure; if your institution
  uses its own VPC, IT will need to adapt the network steps.)

Every command runs in **AWS CloudShell**, a terminal in your browser, so
nothing is installed on your computer.

ECS has no folder for the registrar's nightly roster files, so on this
setup **instructors upload their own rosters** ([Rosters](../rosters.md)).

## 2. Open CloudShell and choose names

1. Sign in to the [AWS console](https://console.aws.amazon.com) and pick your
   region at the top right (for example, **US East (N. Virginia)**).
2. Choose the **CloudShell** icon (`>_`) in the top bar.
3. Paste these lines and press **Enter**. Change `America/New_York` to your
   time zone.

   ```bash
   REGION=$(aws configure get region || echo $AWS_REGION)
   ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
   TZ_NAME=America/New_York
   DB_PASSWORD=$(openssl rand -hex 16)
   ADMIN_USER=itadmin
   ADMIN_PASSWORD=$(openssl rand -base64 18)
   echo "Account $ACCOUNT in $REGION"
   echo "Admin login: $ADMIN_USER / $ADMIN_PASSWORD"
   ```

   **Copy the admin login somewhere safe now.** If CloudShell closes before
   you finish, see [If CloudShell closed](#if-cloudshell-closed).

## 3. Create the database

```bash
aws rds create-db-instance --db-instance-identifier hicsum-db \
  --engine postgres --db-instance-class db.t4g.micro --allocated-storage 20 \
  --master-username hicsum --master-user-password "$DB_PASSWORD" \
  --db-name hicsum --backup-retention-period 7 --no-publicly-accessible \
  --storage-encrypted >/dev/null
aws rds wait db-instance-available --db-instance-identifier hicsum-db
DB_HOST=$(aws rds describe-db-instances --db-instance-identifier hicsum-db \
  --query 'DBInstances[0].Endpoint.Address' --output text)
echo "Database: $DB_HOST"
```

The `wait` line takes 5 to 15 minutes and prints nothing. **You should see**
`Database: hicsum-db....rds.amazonaws.com`. (`db.t4g.micro` is the smallest
size, enough to start; you can change it later in the RDS console.)

## 4. Store the secrets

```bash
for pair in "database-url=postgres://hicsum:$DB_PASSWORD@$DB_HOST:5432/hicsum?sslmode=require" \
            "secret-key=$(openssl rand -hex 32)" \
            "admin-password=$ADMIN_PASSWORD"; do
  aws secretsmanager create-secret --name "hicsum/${pair%%=*}" \
    --secret-string "${pair#*=}" --query ARN --output text
done
```

**You should see** three lines starting `arn:aws:secretsmanager:`.

## 5. Create the two roles ECS needs

These are the standard roles from AWS's ECS Express Mode guide, plus
permission to read Hicsum's secrets. If your account already has them, the
`create-role` lines say `EntityAlreadyExists`; that's fine.

```bash
aws iam create-role --role-name ecsTaskExecutionRole --assume-role-policy-document \
  '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs-tasks.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
aws iam attach-role-policy --role-name ecsTaskExecutionRole \
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
aws iam put-role-policy --role-name ecsTaskExecutionRole --policy-name hicsum-secrets \
  --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Action\":\"secretsmanager:GetSecretValue\",\"Resource\":\"arn:aws:secretsmanager:$REGION:$ACCOUNT:secret:hicsum/*\"}]}"
aws iam create-role --role-name ecsInfrastructureRoleForExpressServices --assume-role-policy-document \
  '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
aws iam attach-role-policy --role-name ecsInfrastructureRoleForExpressServices \
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSInfrastructureRoleforExpressGatewayServices
echo done
```

## 6. Build Hicsum into your account

ECS runs a prebuilt container image, so build one and store it in Amazon ECR:

```bash
git clone https://github.com/mrothlis/hicsum.git
cd hicsum
aws ecr create-repository --repository-name hicsum >/dev/null
IMAGE=$ACCOUNT.dkr.ecr.$REGION.amazonaws.com/hicsum:latest
aws ecr get-login-password | docker login --username AWS --password-stdin ${IMAGE%%/*}
docker build -t $IMAGE . && docker push $IMAGE
```

The build takes 3 to 8 minutes. **You should see** `Login Succeeded` and,
at the end, a line with `latest: digest: sha256:...`.

## 7. Start it

```bash
SECRET_ARNS=$(for n in database-url secret-key admin-password; do
  aws secretsmanager describe-secret --secret-id hicsum/$n --query ARN --output text; done)
read DB_ARN KEY_ARN ADMIN_ARN <<< $(echo $SECRET_ARNS)
SITE=hicsum.ecs.$REGION.on.aws
aws ecs create-express-gateway-service --service-name hicsum \
  --execution-role-arn arn:aws:iam::$ACCOUNT:role/ecsTaskExecutionRole \
  --infrastructure-role-arn arn:aws:iam::$ACCOUNT:role/ecsInfrastructureRoleForExpressServices \
  --health-check-path /healthz \
  --scaling-target '{"minTaskCount":1,"maxTaskCount":1}' \
  --primary-container "{\"image\":\"$IMAGE\",\"containerPort\":8000,
    \"environment\":[{\"name\":\"DJANGO_SUPERUSER_USERNAME\",\"value\":\"$ADMIN_USER\"},
      {\"name\":\"DJANGO_BEHIND_HTTPS_PROXY\",\"value\":\"true\"},
      {\"name\":\"DJANGO_SSL_REDIRECT\",\"value\":\"true\"},
      {\"name\":\"DJANGO_ALLOWED_HOSTS\",\"value\":\"$SITE\"},
      {\"name\":\"DJANGO_CSRF_TRUSTED_ORIGINS\",\"value\":\"https://$SITE\"},
      {\"name\":\"HICSUM_SITE_URL\",\"value\":\"https://$SITE\"},
      {\"name\":\"TIME_ZONE\",\"value\":\"$TZ_NAME\"},
      {\"name\":\"WEB_CONCURRENCY\",\"value\":\"2\"}],
    \"secrets\":[{\"name\":\"DATABASE_URL\",\"valueFrom\":\"$DB_ARN\"},
      {\"name\":\"DJANGO_SECRET_KEY\",\"valueFrom\":\"$KEY_ARN\"},
      {\"name\":\"DJANGO_SUPERUSER_PASSWORD\",\"valueFrom\":\"$ADMIN_ARN\"}]}" \
  --monitor-resources
```

AWS creates the load balancer, certificate and service, and shows progress
(5 to 10 minutes). Press **Ctrl+C** once it says the service is active.

**Now let the app reach the database.** ECS made a security group for the
app; allow it into the database's security group:

```bash
APP_SG=$(aws ecs describe-services --cluster default --services hicsum \
  --query 'services[0].networkConfiguration.awsvpcConfiguration.securityGroups[0]' --output text)
DB_SG=$(aws rds describe-db-instances --db-instance-identifier hicsum-db \
  --query 'DBInstances[0].VpcSecurityGroups[0].VpcSecurityGroupId' --output text)
aws ec2 authorize-security-group-ingress --group-id $DB_SG --protocol tcp --port 5432 \
  --source-group $APP_SG >/dev/null && echo "database reachable"
echo "Hicsum: https://$SITE/"
```

Until this rule exists the app can't start (it restarts on its own every
minute or so), so give it 2 to 3 minutes after this. Then open the address:
**you should see** the Hicsum sign-in page with a padlock. Open it followed
by `/healthz`: **you should see** `ok`. Sign in with the admin login from
step 2.

> If the address differs, find the real one in the ECS console under
> **Clusters, default, Services, hicsum**, or with
> `aws ecs describe-express-gateway-service --service-arn <the service ARN>`,
> and put it in `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` and
> `HICSUM_SITE_URL` (see [Changing a setting](#changing-a-setting)).

`minTaskCount` 1 keeps one copy always running, so the first check-in of the
morning doesn't wait. `maxTaskCount` 1 keeps database changes on updates
simple; several copies also work (check-in codes and limits are shared
through the database).

## 8. Use your own web address

Ask whoever runs your DNS to point your address (for example
`attendance.example.edu`) at the load balancer, and request a certificate
for it in **AWS Certificate Manager** that IT adds to the load balancer's
HTTPS listener. Your AWS or network team will know which they prefer. Then
add the address to `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`
(separated from the existing value by a comma), and set `HICSUM_SITE_URL`
to it, so the check-in QR code uses it.

## 9. Set it up for your institution

Follow **[Set up Hicsum for your institution](set-up.md)** (skip its step 1:
your admin login exists). Where it says `python manage.py`, see
[Running a command](#running-a-command).

### Changing a setting

In the ECS console open **Clusters, default, Services, hicsum**, then
**Update**, and change the environment variables of the container. Put
secret values (such as an SSO client secret or mail password) in Secrets
Manager under `hicsum/` and add them as a secret, not plain text. Saving
starts a new copy with the new settings (avoid class hours).

### Running a command

ECS has no terminal for the app, so commands run as a **one-off task**: a
copy of Hicsum that runs one command and stops. Set this up once per
CloudShell session:

```bash
TD=$(aws ecs describe-services --cluster default --services hicsum \
  --query 'services[0].taskDefinition' --output text)
NET=$(aws ecs describe-services --cluster default --services hicsum \
  --query 'services[0].networkConfiguration' --output json)
CONTAINER=$(aws ecs describe-task-definition --task-definition $TD \
  --query 'taskDefinition.containerDefinitions[0].name' --output text)
manage() {
  args=$(printf '"%s",' python manage.py "$@"); args="[${args%,}]"
  aws ecs run-task --cluster default --launch-type FARGATE --task-definition $TD \
    --network-configuration "$NET" \
    --overrides "{\"containerOverrides\":[{\"name\":\"$CONTAINER\",\"command\":$args}]}" \
    --query 'tasks[0].taskArn' --output text
}
```

Then run any command, for example:

```bash
manage purge_expired_terms --dry-run
```

It prints the task's ID. Its output is in the log: in the ECS console open
**Clusters, default, Tasks**, choose **Stopped** to see finished ones, open
the task, then **Logs**. Commands that ask questions (such as
`createsuperuser`) can't run this way; use the `DJANGO_SUPERUSER_USERNAME`
and `DJANGO_SUPERUSER_PASSWORD` settings instead (step 7). Run
`aws ecs describe-services ...` (the `TD=` line) again after changing a
setting, so commands use the newest settings.

## 10. The nightly jobs

Once [Running a command](#running-a-command) works, ask your AWS team to add
an **EventBridge Scheduler** schedule that runs the same task every night at
2:30 AM with the command override `["python","manage.py","run_nightly"]`
(the console's **ECS RunTask** target asks for the same cluster, task
definition, network and override used above). It sends absence alert emails
(if turned on), clears "one check-in per phone" records, and deletes terms
past `RETENTION_DAYS_AFTER_TERM` (if set). Because it uses the service's
task definition, it has the same settings as the app; when you change a
setting, point the schedule at the new task definition revision.

## 11. Backups

RDS backs up the database every day and keeps seven days (step 3). To
restore, open the database in the RDS console, choose **Actions**, then
**Restore to point in time**. Keep a copy of the passwords from step 2 in
your institution's password vault. Backups hold student records too: keep
the retention no longer than your records schedule allows.

## 11a. Security settings for this setup

Most of the hardening is already in place:

- **Encrypted data.** The database and its backups are encrypted at rest
  (`--storage-encrypted` in step 3), and `sslmode=require` (step 4)
  encrypts the connection to it.
- **The app runs as an ordinary user** inside its container, not as an
  administrator.
- **Logs.** Everything Hicsum writes, including its audit trail (every
  attendance change, report view and download), goes to the service's logs
  in **CloudWatch**. In the ECS console open **Clusters, default, Services,
  hicsum**, then **Logs**. Your security office can forward those logs to
  their log system. For one JSON object per line, add the setting
  `LOG_FORMAT` = `json` ([Changing a setting](#changing-a-setting)).
- **Secrets** live in Secrets Manager (step 4), not in the image.

Once everything works over HTTPS, add **HSTS**, so browsers refuse plain
HTTP: the setting `DJANGO_HSTS_SECONDS` = `3600`
([Changing a setting](#changing-a-setting)). After a week with no problems,
raise it to `31536000` (a year).

## 11b. Absence alert emails (optional)

Ask IT for a mail relay that accepts **port 587 with a login** (cloud
platforms block port 25): your institution relay, Microsoft 365 or Google
Workspace SMTP relay, Amazon SES or similar, plus an approved sender
address. Add these settings to the service
([Changing a setting](#changing-a-setting)), with your values:
`ABSENCE_EMAILS` = `true`, `EMAIL_HOST` (for example
`email-smtp.us-east-1.amazonaws.com` for Amazon SES), `EMAIL_PORT` = `587`,
`EMAIL_USE_TLS` = `true`, `EMAIL_HOST_USER` and `DEFAULT_FROM_EMAIL`. Put
the relay password in Secrets Manager as `hicsum/email-password` and add it
as the secret `EMAIL_HOST_PASSWORD`. Then point the nightly schedule (step
10) at the new task definition revision, since it sends the emails.

## 12. Updating

Pick a time with no classes. In CloudShell, from the `hicsum` folder (after
the step 2 lines):

```bash
git pull
IMAGE=$ACCOUNT.dkr.ecr.$REGION.amazonaws.com/hicsum:latest
aws ecr get-login-password | docker login --username AWS --password-stdin ${IMAGE%%/*}
docker build -t $IMAGE . && docker push $IMAGE
aws ecs update-service --cluster default --service hicsum --force-new-deployment >/dev/null
```

ECS starts the new version; database changes apply when it starts.

## If CloudShell closed

Run the step 2 lines again **except** the two `PASSWORD` lines (the
passwords are already stored), then:

```bash
cd ~/hicsum
```

## Troubleshooting

| Problem | What to do |
|---|---|
| See Hicsum's log | ECS console: **Clusters, default, Services, hicsum, Logs**. Or CloudWatch, log groups starting `/aws/ecs/default/hicsum`. |
| The service keeps restarting, or the log says `could not connect` or `timeout` | The database rule in step 7 is missing. Run that block again. |
| "Bad Request (400)" | `DJANGO_ALLOWED_HOSTS` doesn't include the address you used (step 7 or 8). |
| The QR code opens the AWS address, not yours | Set `HICSUM_SITE_URL` (step 8). |
| `Unable to assume the service linked role` | IAM changes take a minute to spread. Wait a minute and run step 7 again. |
| `docker: command not found` in CloudShell | Your region's CloudShell may not include Docker. Build on any computer with Docker using the same commands, or ask IT. |

## Removing it

Keep an export first if your retention schedule requires the records.
Delete the service in the ECS console (**Clusters, default, Services,
hicsum, Delete**), which also removes its load balancer, then:

```bash
aws rds delete-db-instance --db-instance-identifier hicsum-db --skip-final-snapshot >/dev/null
aws ecr delete-repository --repository-name hicsum --force >/dev/null
for n in database-url secret-key admin-password email-password; do
  aws secretsmanager delete-secret --secret-id hicsum/$n --force-delete-without-recovery >/dev/null 2>&1
done
```
