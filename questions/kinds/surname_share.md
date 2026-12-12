### `surname_share`
How many people share a surname, from the 2010 Census surname file (every surname with 100 or more
people). Used by us-surname.

`params`: `dataset` (sharded by the first two lowercase letters a-z of the surname; the kind computes
the shard from the input, so no `shard` param), `totals` (people and surnames listed), `name` (the
text input), `notFound` (error template), `barsTitle`, and `races`: `[[label, index], ...]`, one bar
per published share in the surname's record (index into `[rank, count, per100k, white, black, api,
aian, 2prace, hispanic]`); suppressed shares are left out.

Values: `surname` (letters only, first capital), `rank`, `count`, `oneIn`, `listed`, `people`.
