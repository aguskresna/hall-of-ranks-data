### `stacked_odds`
The chance that a person of a sex and age meets several standards at once, out of everyone of that
sex and age (or out of a narrower group, see `given`). Used by us-dream-partner, us-how-rare and
us-earning-odds; the kind is general, so new "what are the odds that…" questions only need catalog
entries.

Counted together from `us.acs.partner_pool` (ACS group counts by sex, age band, not married,
children at home, race, minimum education, at or above each income): marital status, children,
race, education and income. Applied per age band as if unrelated to the rest: height and obesity
(`us.nhanes.body`), smoking and orientation (`us.nhis.traits`). People per single year of age come
from `us.acs.singles` (`all`), so an age range is counted year by year and each year takes its band's
shares. When a combination has too few survey records at that income, its count is the group's size
times the income share of the broader group (same sex, age band and education; same sex and band;
then all ages), flag `approx`.

`params`:
- datasets: `pool`, `singles`, `body`, `traits`;
- input keys (leave out a standard by leaving out its key): `sex`; `ages` (a range) or `age` (one age:
  everyone in its age band); `minHeight` (cm, 0 = any), `minIncome` (USD; rounded down to the
  nearest published step, flag `rounded`), `minEdu` (0-4), `races` (a multi input, or a select whose
  `*` means any), `excludeMarried`, `noKids`, `notObese`, `nonSmoker` (toggles), `orientation`
  (`any`, `straight`, `gay`, `bisexual`);
- `given`: standard ids that define the group instead of filtering it (`["edu", "race"]`: "of men
  with a degree, the share who earn $100,000"); no bar drops them;
- `labels`: a label per standard id (`single`, `kids`, `race`, `edu`, `income`, `height`, `body`,
  `smoke`, `orientation`), filled (may use `{incomeUsed}`, `{heightText}`, `{label.KEY}`); without one,
  the chosen option's label; races without a label are joined with `or`;
- `people` (phrase, may use `{lo}`, `{hi}` and `phrases`), `phrases` (more named phrases);
- `without` (bar label, `{standard}`), `allOfThem` (the marked bar), `barsTitle`, `limit` (6);
- `tiers`: `[[floor share, name], …]` from most common; the score is 5 for the first, 1 for the last;
- `noPeople`, `tooFew` (messages); `stats`, `caveats` (conditional lists as in the other kinds).

Values: `share`, `oneIn`, `match`, `everyone` (the group's size), `people`, `lo`, `hi`, `score`,
`scoreMax`, `tier`, `count` (standards picked), `incomeUsed`, `heightText`.
Flags: `otherSurveys`, `income`, `kids`, `rounded`, `approx`.
Grid: share. Bars ("what limits you most", only with two or more standards): the share with each
standard dropped, biggest first, then all of them, marked.

### The odds line (`text.odds`, every kind)
An optional template shown under the headline that says the result as a chance for a random person.
It is left out when a placeholder in it has no value. Rank kinds give `{chanceBelow}`,
`{chanceAbove}` (percentages) and `{oddsBelow}`, `{oddsAbove}` ("1 in 4" below a half, "7 in 10"
above); share kinds give `{odds}` for `{share}`.
