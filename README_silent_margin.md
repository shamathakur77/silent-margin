# The Silent Margin — run guide

One question: in how many of Sweden's 290 kommuner did the foreign-citizen
electorate (or just its non-voters) outnumber the 2022 victory margin?

## Run it (2 minutes)
    pip install pandas requests openpyxl lxml
    python silent_margin_analysis.py

Output: headline counts in the terminal + `silent_margin_290.csv`
(per kommun: eligible KF/RD, foreign-citizen electorate, margin, flags),
sorted so the tightest-margin kommuner are on top — your story leads.

The script discovers Valmyndigheten's current file links from their index
page, so nothing is hard-coded. If their page changes wording it tells you
loudly which link it could not find. If a column name differs, the error
prints every available column so the fix is a one-word edit.

## Nightly agent (optional, later)
Drop this in `.github/workflows/nightly.yml`, add rendering of one stat
card (reuse the SVG pipeline from the carousel) and you have the
overnight publisher:

    name: silent-margin-nightly
    on:
      schedule: [{cron: "30 4 * * *"}]
      workflow_dispatch: {}
    jobs:
      run:
        runs-on: ubuntu-latest
        steps:
          - uses: actions/checkout@v4
          - uses: actions/setup-python@v5
            with: {python-version: "3.12"}
          - run: pip install pandas requests openpyxl lxml
          - run: python silent_margin_analysis.py
          - uses: actions/upload-artifact@v4
            with: {name: results, path: silent_margin_290.csv}

## Integrity notes (cite these, they protect you)
- Method is conservative: RD eligible counts include Swedes abroad, so the
  foreign-citizen electorate is slightly UNDERestimated.
- 40% group turnout is SCB's published figure for the group nationally;
  per-kommun group turnout is not published, so FLAG B is an estimate and
  must be labelled as such.
- Data: Valmyndigheten open data (attribution required) + SCB.
