# UK Local Authority Names and Codes Lookup
 
An easier to download version of this can be found at: https://mysociety.github.io/uk_local_authority_names_and_codes/

--

Lookup between the many, many different ways of naming and coding UK local authorities.

If you ever try to match UK local authority statistics against each other you'll quickly find your efforts frustrated by inconsistent uses of official codes and different versions of LA names. These lookups are an on-going tool to help translate between these. 

To update this information, update the files in the `data/source` folder:

* `data/source/local-authority-info.json` is the core file, with most key relational information.
* `data/source/lookups` contains csvs which will be merged on the basis of keys in the main file. This is mostly for lookups between ID schemes.

Updating these files and pushing to github will trigger a rebuild and test of the output files.

The output files available are in the `data` directory:

* `uk_local_authorities.csv` - big lookup table. 
* `lookup_name_to_registry.csv` combines all alternate names into one column to let you quickly match any data and get back a canonical code (which can be checked against the other table to convert to your preferred format). Also combined with this [name lookup](https://github.com/openregister/local-authority-data/edit/master/maps/name.tsv) from openregister for fuller coverage.
* `lookup_gss_to_registry.csv` file converts from present and former GSS LAD codes (which refer to the boundary shape rather than the authority to the canonical code. 
* `lookup_lsoa_to_registry.csv` lookup from lsoa/datazone/soa to *current* local authority. 

## Maintaining field definitions

Edit [shared_fields.yaml](data/packages/shared_fields.yaml) for wording and
annotations common to the two packages. Each package defines the lookup
description for `local-authority-code` in `datapackage.yaml` under
`custom.shared_fields`. Each registry overrides the description and sets
the identifier role to `primary`. The GSS lookup also overrides its wording
because it includes former codes. Published schemas include the resolved
metadata.

## Reading alternative names

In both register CSVs and the legacy CSV, split `alt-names-pipe-separated` on
`|` to get individual names. A blank cell means there are no alternative names.
For example, `Armagh City, Banbridge and Craigavon` is a single name.
The original `alt-names` column still uses commas for compatibility.

In the standalone register JSON files, `alt-names` is already an array.

## Testing offline

Initialise the submodule, then build and validate both packages with uv.

```sh
git submodule update --init --recursive
uv run dataset build --all
uv run dataset validate --all
```

## Resolving councils and joining datasets

Start with `uk_la_past_current` for current and historical councils. Choose
`uk_la_future` if planned reorganisations matter. Combining the two registers would
count many councils twice. Use the name lookup from the package you choose.

Each package includes worked DuckDB queries in `datapackage.json` under
`custom.recipes`. Examples show how to trace Somerset’s reorganisation,
look up a former GSS code, identify councils serving a small area and
find planned successors to Surrey County Council.

The mySociety `local-authority-code` identifies an organisation across boundary
changes. Keep it as text including punctuation, for example `NIR-A`.
Codes originally drew on the official registers and can diverge from BS-6879.
Names can refer to several bodies. Select distinct candidate codes, check
dates and tiers, then join observations to the registry by code.

## Useful fields

* `official-name` gives the recorded long name. See the alias formats above.
* `county-la` and `combined-authority` link to overlapping organisations.
* `gss-code` and `former-gss-codes` describe statistical geographies without validity dates.
* `gov-uk-slug` identifies a council on GOV.UK.
* snac - old ONS Standard Names and Codes code
* os - Ordnance Survey code
* old-ons-la-code - old ONS code for local authorities. 
* ofcom - variant on snac authority code used in coding survey responses (for instance in OFCOM's [Connected Nations report](https://www.ofcom.org.uk/research-and-data/infrastructure-research/connected-nations-2015))
* ecode - used in [revenue and accounting documents](https://www.gov.uk/government/collections/local-authority-revenue-expenditure-and-financing)

Additional maps can be found [here](https://github.com/openregister/local-authority-data/tree/master/maps).

*The gss code used for the Greater London Authority is the gss code is for London region - when working from code point open use E18000007 and the NHS_HA_code column.

# Dataset analysis

## Counts by authority

| Authority type | Current authorities | Former authorities |
| :--- | :--- | :--- |
| City corporation | 1 | 0 |
| Combined authority | 15 | 2 |
| County | 21 | 6 |
| London borough | 32 | 0 |
| Metropolitan district | 36 | 0 |
| NI district | 11 | 25 |
| Non-metropolitan district | 164 | 40 |
| Scottish unitary authority | 32 | 0 |
| Strategic Regional Authority | 1 | 0 |
| Unitary authority | 63 | 2 |
| Welsh unitary authority | 22 | 0 |

## Unitary/lower tier and total counts

| Lower or unitary? | Count |
| :--- | :--- |
| No | 37 |
| Yes | 361 |
| All | 398 |

## Incomplete lookups

This are optional columns, and not entirely populated.

| column | complete | % |
| :--- | :--- | :--- |
| area | 392 | 98.5% |
| pop-2020 | 392 | 98.5% |
| x | 389 | 97.7% |
| long | 389 | 97.7% |
| lat | 389 | 97.7% |
| y | 389 | 97.7% |
| wdtk-id | 388 | 97.5% |
| BS-6879 | 385 | 96.7% |
| old-register-and-code | 384 | 96.5% |
| open-council-data-id | 373 | 93.7% |
| gov-uk-slug | 371 | 93.2% |
| snac | 361 | 90.7% |
| os | 361 | 90.7% |
| mapit-area-code | 310 | 77.9% |
| ecode | 307 | 77.1% |
| old-ons-la-code | 307 | 77.1% |
| ofcom | 175 | 44.0% |
| os-file | 167 | 42.0% |
| even-older-register-and-code | 22 | 5.5% |

