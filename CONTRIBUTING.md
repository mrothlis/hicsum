# Contributing

## Set up

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt "pytest>=8" "pytest-django>=4.9" "pytest-cov>=6" "ruff==0.17.6"
python -m pytest -q
ruff check . && ruff format --check .
```

Browser checks (accessibility and the check-in flow): start the demo site
with debug off (see `.github/workflows/ci.yml`, job *browser*), then
`cd tests/browser && npm install && npx playwright install chromium && node check_pages.js`.

## Rules

- **Student privacy first.** Don't add fields that store more about students
  than attendance needs. Any new view or download of student records goes in
  the audit trail and has a permission test.
- **Accessibility.** New pages pass the browser checks. Status is never
  shown by colour alone.
- **Honest docs.** Say what has and hasn't been tested on real systems.
- **No inline scripts.** The Content Security Policy blocks them.

## Updating dependencies

Edit `requirements.txt`, then regenerate the lock file:

```bash
uv pip compile --universal --python-version 3.10 --generate-hashes requirements.txt -o requirements-lock.txt
```
