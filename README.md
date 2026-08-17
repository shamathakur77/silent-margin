# The Silent Margin

In the 2022 Swedish municipal elections, in **98 of 290 kommuner**, eligible
foreign citizens outnumbered the victory margin between the top two parties.
Their non-voters alone exceeded the margin in an estimated **60 kommuner**.

- `silent_margin_290.csv` — per-kommun results (eligible KF/RD, group size, margin, flags)
- `silent_margin_analysis(9).py` — reproduces everything from Valmyndigheten's open files
- `README_silent_margin.md` — method, caveats, nightly automation

**Method in one line:** eligible(kommunval) − eligible(riksdag) = the foreign-citizen
electorate; compare to the top-2 margin from the final results. Conservative at
every step; self-validating against a hand-verified pilot (Södertälje).

Data: Valmyndigheten (öppna data, källa angiven) + SCB. Free to reuse with attribution.
Not affiliated with any party. Built by [Shama Thakur](https://www.linkedin.com/in/shama-t-b7250632).
