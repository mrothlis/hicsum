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

<a id="ground-rules"></a>
## Rules

- **Student privacy first.** Don't add fields that store more about students
  than attendance needs. Any new view or download of student records goes in
  the audit trail and has a permission test.
- **Accessibility.** New pages pass the browser checks. Status is never
  shown by color alone.
- **Honest docs.** Say what has and hasn't been tested on real systems.
- **No inline scripts.** The Content Security Policy blocks them.

## Updating dependencies

Edit `requirements.txt`, then regenerate the lock file:

```bash
uv pip compile --universal --python-version 3.10 --generate-hashes requirements.txt -o requirements-lock.txt
```

## Documentation

The documentation is the Markdown in `docs/`, readable on GitHub and also
buildable as a website with [MkDocs](https://www.mkdocs.org/) and the
Material theme (`mkdocs.yml`). To preview it while you write:

```sh
pip install -r requirements-docs.txt
mkdocs serve            # then open http://127.0.0.1:8000
mkdocs build --strict   # what CI runs: fails on broken links and anchors
```

A new page must also be added to `nav:` in `mkdocs.yml`. Write for readers
with little systems experience: plain words, full sentences, every step
spelled out, and a link to the [glossary](docs/glossary.md) for technical
terms. Screenshots use the fictional demo institution and need alt text; rebuild
them as described in the [feature guide](docs/feature-guide.md#rebuilding-the-screenshots).
The faculty quick-start PDF is built from `docs/quick-start/` with
`docs/quick-start/build.js`.

**Publishing the website (maintainers, once).** The `Docs` workflow builds
the site on every pull request. Publishing to GitHub Pages is off until a
maintainer turns Pages on (**Settings, Pages, Source: GitHub Actions**; a
private repository needs a GitHub plan that allows Pages) and sets the
repository variable `DOCS_PAGES_ENABLED` to `true`.

## Releases

Versions follow [Semantic Versioning](https://semver.org/). To release:
move the "Unreleased" notes in CHANGELOG.md under the new version number,
set `version` in `pyproject.toml` and `CITATION.cff`, merge, then tag the
merge commit (`git tag v0.1.0-alpha && git push origin v0.1.0-alpha`) and
create a GitHub release from the tag with the same notes.

Attach the software bill of materials (SBOM) to the release, so IT staff can
see every package the release runs with: open the CI run for the tagged
commit, download the `sbom` artifact, and add `hicsum-sbom.cdx.json` to the
release, renamed with the version.
