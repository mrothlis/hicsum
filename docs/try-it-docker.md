# Try Hicsum on your own computer (Docker, fictional data)

About 10 minutes, most of it waiting for the first download. Nothing here
touches real student data.

1. **Install Docker Desktop** for Windows or Mac from docker.com and start it.
2. **Get the code.** On the repository's GitHub page, choose *Code, Download
   ZIP*, and unzip it. (Or `git clone` it.)
3. **Make a settings file.** In the unzipped folder, create a file named
   `.env` (with the dot) containing:

   ```
   DJANGO_SECRET_KEY=trial-only-not-secret-change-me-0123456789abcdefghij
   DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
   DJANGO_CSRF_TRUSTED_ORIGINS=http://localhost:8000
   POSTGRES_PASSWORD=trial-only-password
   TIME_ZONE=America/New_York
   HICSUM_INSTITUTION_NAME=Trial copy
   # Turn on every optional feature, so you can see them all.
   CHECKIN_LOCATION_ALLOWED=true
   ABSENCE_EMAILS=true
   ABSENCE_EMAILS_TO_ADVISORS=true
   ```

   Emails aren't sent anywhere in a trial: with no mail server set, they are
   printed instead. Alerts normally go out overnight; to see them now, run
   `docker compose exec app python manage.py send_absence_alerts` after
   setting a number under *Settings, Absence alert emails* for a section.
4. **Start it.** Open a terminal (Windows: PowerShell) in that folder and run:

   ```
   docker compose up -d --build
   docker compose exec app python manage.py load_demo --yes --password try-it-out-123
   ```

5. **Look around** at http://localhost:8000. Sign in as `demo.instructor`,
   `demo.student`, `demo.admin` or `demo.colleague` (a teacher who doesn't use
   Hicsum), all with the password `try-it-out-123`.
   - To try check-in, sign in as the instructor in one browser window, open
     *BIOL 1107*, *Take attendance today*, *Start student check-in*. Then
     open a private window, sign in as `demo.student`, go to
     http://localhost:8000/c/ and type the code.
   - Your browser's narrow-window or phone view (developer tools) shows the
     phone layout.
6. **Stop it** with `docker compose down`. To erase the trial data too, run
   `docker compose down -v`.

This setup is for a trial on one computer only: it has no HTTPS and a
password everyone knows. For a real server, follow
[Install: choose your setup](install/README.md).
