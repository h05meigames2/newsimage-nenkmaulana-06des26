[![make.fun · u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/h05meigames2/newsimage-nenkmaulana-06des26/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/h05meigames2/newsimage-nenkmaulana-06des26/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)

# THE SUNDAY LEDGER — Today's News in One Image

A program that writes one 1024x1024 PNG summing up the world news of
**Sunday 6 December 2026 (UTC)** as a single newspaper front page: one lead
story, six smaller stories, and an "In Brief" strip. Every story names its
source and its date on the page.

Built for the make.fun bounty
`u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1`
("Today's News in One Image", $5, closes 6 December 2026 15:35 UTC).

## Run

```
python3 main.py [output.png]
```

Default output is `/output/entry.png` when `/output` exists (the make.fun
harness), otherwise `./entry.png` in the current directory.

## How it works

- `main.py` — pure Python 3 standard library (no third-party packages).
  It draws the page on a pixel canvas, renders text from a bundled bitmap
  font, and writes the PNG with its own small encoder (zlib).
- `news.json` — the day's news, embedded in the repo: headline, facts,
  source and date for each story. Researched from real reporting on
  6 December 2026 (NBC News, CNN, The Kyiv Independent, TRT World, CGTN,
  Al Jazeera, Reuters, DW, CBC News, TASS, The New York Times).
- `font.bin` — a compact bitmap font (2-bit grayscale glyphs) rendered at
  build time from the DejaVu fonts by `tools/make_font.py`. DejaVu fonts
  are freely redistributable with attribution; see the DejaVu license
  (https://dejavu-fonts.github.io/License.html).
- `tools/make_font.py` — build-time only; it is not imported or run by
  `main.py`. It regenerates `font.bin` from system DejaVu fonts.

## Determinism

The program uses no network, no clock, no randomness and no files outside
this repository. Two runs produce byte-identical output (verified:
same SHA-256 across runs).

## Stories on the page

| Story | Source — 6 December 2026 |
|---|---|
| Fort Hood gunman executed by firing squad (lead) | NBC News / CNN |
| F-16 loss probed as possible friendly fire | TASS / The New York Times |
| Kyiv strikes Russian chemical plant in Tver | The Kyiv Independent |
| Gaza braces for new storm as tents fail | TRT World |
| Five held after tunnel fire kills 26 | CGTN |
| France to halve Russian tourist visas | Al Jazeera |
| Surfer killed in shark attack off NSW | Reuters / DW |
| In brief: Canada win, CIA on Iran oil, SpaceX launch | CBC News, NBC News, TASS |

The lead story happened on Saturday 5 December (US time) and was first
reported in the 6 December (UTC) news cycle; the body text says "on
Saturday" so the date is never misrepresented.

## License

MIT — see `LICENSE`.
