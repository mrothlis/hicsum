# Moving Hicsum to a new server

Use this when the old server is being retired, re-platformed or moved to a
cloud VM. The whole move is a backup on the old server and a restore on the
new one; people see minutes of downtime, at a time you choose. This exact
procedure runs in the project's CI on every change to the install script
(`.github/workflows/server-move.yml`), so it is known to work.

Before you start:

- You need the newest **backup file** from the old server and, if backups are
  encrypted, the **backup passphrase** (the file `BACKUP_PASSPHRASE_FILE`
  points at). Without the passphrase an encrypted backup cannot be opened.
- Install the **same Hicsum release** on the new server that the old one
  runs. `git describe --tags` in the old server's Hicsum folder shows its
  version.

## On the old server

1. Make a fresh backup and prove it restores:

   ```
   sudo ./hicsum.sh backup
   sudo ./hicsum.sh verify-backup
   ```

2. Copy the newest file in `backups/` to the new server (with `scp`, a share,
   or a USB drive). If backups are encrypted, copy the passphrase file too —
   separately from the backup, if you can.

3. Leave the old server running for now. It keeps serving people until the
   very end.

## On the new server

4. Get the code, on the same release as the old server:

   ```
   git clone https://github.com/mrothlis/hicsum.git
   cd hicsum
   git checkout vX.Y.Z        # the old server's version
   ```

5. Install as usual (`install-docker`, `configure` and `start` — see
   [the install guide](linux-docker.md)). Answer `configure` with the **same
   web address** as the old server. Skip creating an administrator: the
   restore brings every login over.

6. Put the backup in:

   ```
   sudo ./hicsum.sh restore /path/to/hicsum-DATE.tar.gz --with-files
   ```

   `--with-files` also brings over the data folder (roster drop files,
   certificates). The old server's settings are saved as `.env.from-backup`.

7. Carry the settings that must not change over from `.env.from-backup`:

   ```
   diff .env .env.from-backup
   ```

   Copy at least **`DJANGO_SECRET_KEY`** into `.env` (it signs sessions;
   with a new key, everyone is signed out). Also copy any `EMAIL_`, `SSO_`,
   `ROSTER_` and `BACKUP_` lines the new file doesn't have. Then:

   ```
   sudo ./hicsum.sh restart
   sudo ./hicsum.sh check
   ```

8. Schedule the jobs (the nightly backup and the monthly restore test) on
   the new server — they do not move by themselves:

   ```
   sudo ./hicsum.sh schedule-jobs
   ```

## The switch

9. Point the web address (DNS) at the new server. With `HTTPS automatic`,
   the new server fetches its own certificate within a minute of the first
   visit after DNS moves; nothing to copy. With `own-certificate`, copy the
   certificate files over first (see the install guide).

10. Watch the new server take traffic (`sudo ./hicsum.sh logs app`), sign
    in, and run `sudo ./hicsum.sh check`. When all is well:

    ```
    sudo ./hicsum.sh stop        # on the OLD server
    ```

    Keep the old server off but intact for a week or two, in case something
    was missed, then retire it (`sudo ./hicsum.sh uninstall` wipes its
    data).

## If something goes wrong

The old server is untouched until step 10: point DNS back at it and start it
again (`sudo ./hicsum.sh start`), and you are back where you began. Work
done on the new server after the backup was made (new marks, new check-ins)
is only on the new server — that is why the switch is best done at a quiet
hour, right after a fresh backup.
