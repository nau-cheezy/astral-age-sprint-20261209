# astral-age-sprint-20261209

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/nau-cheezy/astral-age-sprint-20261209/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/nau-cheezy/astral-age-sprint-20261209/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

One minute of star magic: a program that draws the pilot for an 80s
New Age space magic fantasy series, for make.fun's
[Astral Age Sprint: One Minute of Star Magic](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
bounty ($2 in USDC).

## The entry

The bounty description talks about a vertical MP4 video, but the
competition's own resolution and gate say the program writes one image
to `/output/entry.png` — a whole PNG or JPEG, at most 1 MiB and
1024x1024 px — and the judge sees "a sheet of 8 stills taken from the
video at equal spacing, in time order". This program follows the gate:
it writes a 1024x1024 PNG contact sheet of 8 distinct vertical stills
(256x512 each), one story across 60 seconds:

1. **Arrival** — the hooded traveller on a ridge under a ringed planet.
2. **Crystal path** — walking between neon crystals, chrome shards above.
3. **The sigil ignites** — close on the traveller raising the staff.
4. **The portal** — concentric rings open; the traveller steps in.
5. **Star corridor** — a floating chrome temple, a bridge of light.
6. **The monolith** — a giant crystal slab carved with sigils.
7. **The sky erupts** — aurora ribbons, the orb bursts with light.
8. **Star magic** — the traveller small under one huge bright star.

The same hooded traveller — dark cloak, glowing eyes, staff with a lit
orb — appears in the first still and returns in every later one. Nebula
skies, glowing sigils, chrome geometry and airbrushed colour carry the
80s New Age mood. Everything is drawn procedurally by the program:
no downloaded images, audio, clips, logos or characters from anywhere
else, no network at run time.

## Run it

```sh
python3 main.py
```

`main.py` (Python 3, standard library only, offline) renders the 8
stills, lays them out 4 across and 2 down in time order, and writes
`$MAKEFUN_OUTPUT_DIR/entry.png` (default `/output`) with mode 0644,
then prints its path. It checks the gate itself before reporting
success: the file must be a whole PNG, 1024x1024, at most 1 MiB.
The run is deterministic — fixed seeds, no clock, no network — so
running it twice produces the same file byte for byte (about 6 seconds
on one CPU).

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>

## License

MIT — see [LICENSE](LICENSE).
