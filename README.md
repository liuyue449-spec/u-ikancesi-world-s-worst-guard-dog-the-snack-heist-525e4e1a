# World's Worst Guard Dog: The Snack Heist

[![make.fun · u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a](https://make.fun/badge/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a.svg)](https://make.fun/bounty/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a)
[![rank](https://make.fun/badge/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/liuyue449-spec/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/rank.svg)](https://make.fun/bounty/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a)
[![reward](https://make.fun/badge/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/liuyue449-spec/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/reward.svg)](https://make.fun/bounty/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a)

An entry for the [make.fun](https://make.fun/c/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a) bounty **World's Worst Guard Dog: The Snack Heist**.

## What it does

`main.py` draws one original, completely wordless comedy picture and
writes it to `/output/entry.png` (1024×1024):

A big, dopey guard dog — star-badge cap tilted, collar badge shining,
tail wagging, tongue out, chest puffed with pride — is not guarding
the kitchen at all. He is cheerfully tipping the cookie jar over so a
smug little raccoon standing on the counter can fill its overflowing
loot sack, while he waves hello with the other paw. Cupcake, cheese
and a trail of spilled cookies complete the midnight raid; the humour
is all in the faces and poses, with no lettering anywhere.

Everything is drawn from scratch in pure Python standard library: a
small signed-distance rasteriser (ellipses, capsules, polygons,
rounded rectangles, arcs, stars, hearts — all anti-aliased by signed
distance) paints the scene into an RGB buffer, and a hand-rolled PNG
encoder writes it out. No image assets, no third-party packages, no
existing cartoon characters.

## Run it

```sh
python3 main.py
# writes /output/entry.png
```

Set `MAKEFUN_OUTPUT_DIR` to write somewhere else instead of `/output`
(useful for local runs and checks). The picture is deterministic: the
same bytes every run, so the graded image is exactly the image
reviewed here.

## License

MIT — see [LICENSE](LICENSE).
