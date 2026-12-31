<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/parapetdns/.github/main/assets/wordmark-dark.svg">
    <img src="https://raw.githubusercontent.com/parapetdns/.github/main/assets/wordmark.svg" alt="Parapet" width="260">
  </picture>
</p>

# Parapet Blocklists

Definitions for the blocklists available in [Parapet](https://parapetdns.com), and the
source of **Parapet Recommended**.

## Layout

| Path | What it is |
|---|---|
| `catalog/<id>.json` | One file per list in the Parapet catalog: name, description, website, category, kind and source URL. |
| `recommended/sources.json` | Community lists that Parapet Recommended is built from. |
| `recommended/additions.txt` | Domains Parapet blocks on top of those sources. |
| `recommended/exclusions.txt` | Entries removed from the sources because they break common sites and apps. |
| `dist/parapet-recommended.txt` | The built list, one domain per line. |
| `dist/catalog.json` | The catalog with entry counts, last-updated times (`updatedOn`) and the time of each list's last successful download (`checkedOn`). |

`dist/` is rebuilt daily by GitHub Actions (`scripts/build.py`). Every entry also blocks
its subdomains.

## Parapet Recommended

Built from:

1. The sources in `recommended/sources.json`: [HaGeZi](https://github.com/hagezi/dns-blocklists)
   Multi PRO and Threat Intelligence Feeds (medium), both GPL-3.0.
2. Cleanup: invalid names, local and reserved TLDs, and names under TLDs that IANA
   does not list are dropped.
3. Exclusions: `example.com` removes that exact name, `*.example.com` removes it and
   every subdomain.
4. Additions from `recommended/additions.txt`.

### License

`dist/parapet-recommended.txt` is derived from HaGeZi's lists and is distributed under
[GPL-3.0](https://github.com/hagezi/dns-blocklists/blob/main/LICENSE), the same license
as its sources. Credit for the source data goes to HaGeZi.

## Contributing

- **Suggest a list:** open an issue with the project page and the direct source URL.
  Popular, actively maintained lists come first.
- **Something broke:** if Parapet Recommended blocks something it shouldn't, open an
  issue with the domain and what broke. For other lists, contact the list's maintainer.
- **Edit locally:** keep `recommended/*.txt` sorted, then run `python3 scripts/build.py --check`.

Brand and customer-copy rules: [BRAND.md](https://github.com/parapetdns/.github/blob/main/BRAND.md).

Support: support@parapetdns.com
