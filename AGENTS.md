# AGENTS.md

This public repo holds the definitions for the blocklists available in Parapet and the source
of **Parapet Recommended**. There is no server: a Python script (standard library only), two
shell reports and GitHub Actions workflows.

## Layout

- `catalog/<id>.json`: one file per list in the Parapet catalog.
- `recommended/`: inputs of Parapet Recommended: `sources.json` (community lists),
  `additions.txt` (extra domains) and `exclusions.txt` (entries removed from the sources).
- `dist/`: built output, `parapet-recommended.txt` and `catalog.json` (entry counts, `updatedOn`
  update times and `checkedOn` times of the last successful download).
- `docs/`: `notes.md`, notes on how the build and the reports behave.
- `scripts/`: `build.py` (check and build), `check-redundant.sh`, `check-nxdomain.sh`.
- `tests/`: unit tests of `build.py`.
- `.github/workflows/`: `build.yml` and two weekly reports.

## Checking a change

```sh
python3 scripts/build.py --check       # offline; the only check CI runs on a pull request
./scripts/check-redundant.sh --fail    # additions already covered by another addition
python3 -B -m unittest discover tests  # offline tests of the build; CI does not run them
```

To try a full build (needs network, rewrites `dist/`), then undo it:

```sh
python3 scripts/build.py
git restore dist
```

## Rules that are easy to break

- Do not edit or commit `dist/`: the workflow builds it, and `main` serves it to users.
- Every entry also blocks its subdomains, so one broad addition can break many sites.
- Excluding a name does not unblock it if a parent domain stays in the list.
- Exclusions filter the sources only. Additions are added afterwards, so
  `*.example.com` in exclusions does not remove `a.example.com` from additions.
- In exclusions, `example.com` removes that exact name; `*.example.com` also its subdomains.
- No `*.` in additions: they already cover subdomains, and `--check` rejects it.
- Keep both `.txt` files sorted in C locale order, ignoring a leading `*.`: that is what
  `--check` compares, so a plain `sort` of the whole file can fail.
- Put comments on their own line: a trailing `# note` makes the entry invalid.
- A name may appear only once across additions and exclusions, or `--check` fails.
- A catalog file needs exactly the keys `id`, `name`, `description`, `website`, `category`,
  `kind`, `source`; `id` matches the file name, `kind` is `block` or `allow`, and
  `source.url` is `https`.
- `--check` does not read `sources.json` or fetch any URL. A build stops if the source of
  Parapet Recommended fails or yields under 1000 domains, so test a new source with a full build.
- Parapet Recommended is GPL-3.0 because its sources are: check a new source's license and
  record it in `sources.json`.

## How a change reaches users

1. A pull request runs `--check` only; it does not build. `main` requires that check to pass
   (see "Protection of main" in `docs/notes.md`).
2. A push to `main` runs `--check`, then `build.py`, and commits `dist/` to `main` if it
   changed. The build pushes that commit with a deploy key, not the workflow token. The key
   is a secret of the `dist` environment, which only `main` may use. Only `--check` runs on
   the commit it pushes.
3. The catalog serves Parapet Recommended from `dist/` on `main` (raw GitHub URL), so that
   commit publishes it. A bad change reaches users with no further step.

The build also runs daily (05:17 UTC) and on manual dispatch, so upstream changes are
published without any merge here.

Renovate is set to automerge its pull requests after their checks pass (`renovate.json`).
With `platformAutomerge`, GitHub does the merge and is only sure to wait for status checks
that branch protection or a ruleset on `main` requires.
