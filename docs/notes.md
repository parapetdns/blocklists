# Project notes

How the build and the reports behave. The rules for changing this repo are in
[AGENTS.md](../AGENTS.md).

## Source parsing and filtering

`parse()` in `scripts/build.py` reads both the catalog sources and the sources of Parapet
Recommended:

- Text from `#` to the end of a line is ignored, and names are lowercased.
- A line holds one name, or starts with `0.0.0.0`, `127.0.0.1`, `::` or `::1` followed by
  one or more names (hosts format). Other lines with several words are skipped.
- A trailing dot and a leading `*.` are removed.
- Invalid names are dropped, including names without a dot, names ending in a number or in a
  reserved label such as `local` or `test`, and names listed in `SKIP_HOSTS`. Adblock-style
  rules such as `||example.com^` are not understood.

For a catalog list, `entries` is the number of names `parse()` yields. Repeated names are
counted each time, and the filters below are not applied.

For Parapet Recommended, the build:

1. Merges the names from all sources in `recommended/sources.json`, without duplicates.
2. Drops names under TLDs that IANA does not list.
3. Applies `recommended/exclusions.txt`.
4. Adds `recommended/additions.txt`. Additions are not filtered by steps 2 and 3.

The result is sorted and written to `dist/parapet-recommended.txt`.

## When a fetch fails

- **Catalog source:** the build prints a warning, keeps the old `entries`, `updatedOn` and
  `checkedOn` and carries on. A list that has no old count gets `null`. There is no minimum
  size here: a source that answers with no usable names is counted as 0, but keeps its old
  `checkedOn`.
- **Parapet Recommended source:** if the fetch fails, or the source yields fewer than 1000
  domains, the build stops.
- **IANA TLD list:** if the fetch fails, or it has fewer than 1000 entries, the build stops.

A build that stops writes nothing to `dist/`, so the previously published files stay.

## updatedOn

`updatedOn` in `dist/catalog.json` is a UTC time set by the build.

- For a catalog list it changes when the entry count changes. New content with the same
  count does not change it.
- For Parapet Recommended it also changes when the list is rewritten with the same count:
  the build compares the file without its first three lines.
- A new list gets the time of its first build.

## checkedOn

`checkedOn` in `dist/catalog.json` is the UTC time of the last build that downloaded the
list successfully, in the same format as `updatedOn`.

- For a catalog list it is set when the source downloads and yields at least one name. If
  the download fails or yields no usable names, the old value is kept.
- For Parapet Recommended it is set on every completed build.
- A list that has never been downloaded successfully since this field was added has no
  `checkedOn`. The field is left out, not set to `null`.

Because of `checkedOn`, `dist/catalog.json` changes on every build, so the daily build now
always makes a commit. This is expected.

## How the build pushes dist/

The build job in `build.yml` commits `dist/` as `github-actions[bot]` with the message
`chore: rebuild lists` and pushes it with a deploy key that has write access. The workflow
token is read-only.

The private key is the secret `DIST_DEPLOY_KEY` of the GitHub environment `dist`, not a
repository secret. The build job runs in that environment, and the environment's branch
rule allows only `main`. A workflow on any other branch cannot read the key, so it cannot
push past the required check (see "Protection of main"). A manual run of the build from
another branch fails at the build job for the same reason.

- A push made with a deploy key starts workflows, unlike a push made with the workflow
  token. The build job is skipped for a push whose newest commit message starts with
  `chore: rebuild lists`, or it would build and push again without end. The check job
  still runs on that commit.
- Do not start the message of another commit with `chore: rebuild lists`: a push to `main`
  ending in such a commit is not built until the next build.
- A pull request runs only the check job and uses no secret.
- To replace the key: add a new deploy key with write access, set the secret
  `DIST_DEPLOY_KEY` of the `dist` environment to its private key, then delete the old
  deploy key. Do not add the key as a repository secret.

## Protection of main

Two rulesets on the repository apply to `main`:

| Ruleset | Rules | Exempt |
|---|---|---|
| `main` | No force push, no deletion. | Nobody. |
| `main checks` | The `check` job must pass on a commit before it reaches `main`. | Deploy keys and the Fabrica app. |

The required check is what makes Renovate's automerge wait for the check.

A GitHub exemption covers every rule of a ruleset, which is why the required check has a
ruleset of its own: the two exempt actors can push commits that have not been checked, but
cannot force-push or delete `main`. They are exempt because their commits reach `main`
before the check has run on them: the build's push of `dist/` (deploy key), and the merges
of tickets, which Fabrica has checked itself.

## Weekly reports

Both run on a schedule and on manual dispatch, and write to the summary of the workflow run.
Neither passes `--fail` to its script, so findings do not fail the run, and neither changes
any file.

| Workflow | When | What it reports |
|---|---|---|
| `nxdomain-report.yml` | Mondays 06:00 UTC | Names in `additions.txt` and `exclusions.txt` that do not resolve cleanly, asked of `1.1.1.1` (`scripts/check-nxdomain.sh`). |
| `redundancy-report.yml` | Wednesdays 06:00 UTC | Entries in `additions.txt` already covered by a parent domain in the same file (`scripts/check-redundant.sh`). |

The first report marks a name as `NXDOMAIN` (gone, a candidate for removal), `NO-A-RECORD`
(no A record, review it) or `UNRESOLVED` (no usable answer, run again before removing it).
Neither report looks at the community sources.

## Adding a catalog list

1. Create `catalog/<id>.json` with exactly the keys `id`, `name`, `description`, `website`,
   `category`, `kind` and `source`. `id` matches the file name, `kind` is `block` or
   `allow`, and `source.url` starts with `https://`.
2. Make sure the source is in a format that `parse()` reads (see above). `--check` does not
   fetch it.
3. Run `python3 scripts/build.py --check`.

The list appears in `dist/catalog.json` after the build on `main`. Do not edit `dist/`.

## Unblocking a domain

This applies to Parapet Recommended. The other catalog lists come straight from their
sources, so report a problem with one of them to its maintainer.

Every entry also blocks its subdomains. A domain stays blocked while it or a parent domain
remains in the list, so first search `dist/parapet-recommended.txt` for the domain and each
of its parents. For `a.b.example.com`, those are `a.b.example.com`, `b.example.com` and
`example.com`. Then handle every match:

- **It is in `recommended/additions.txt`:** remove it there. Exclusions do not filter
  additions.
- **It comes from a source:** add it to `recommended/exclusions.txt`. `example.com` removes
  that exact name; `*.example.com` removes it and every subdomain.

A name can be in both additions and a source. In that case, remove it from the additions and
add it to the exclusions. Excluding a parent unblocks more than the one domain, so check
that this is intended.

Keep the file sorted and run `python3 scripts/build.py --check`.
