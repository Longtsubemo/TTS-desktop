# Pronunciation evaluation (Whisper round trip)

2026-12-02 · commit `cbc5512` · voice `af_heart` · faster-whisper 1.2.1 `small.en` int8 on CPU · 100 sentences · 257.6 s total.

WER = (substitutions + deletions + insertions) / reference words, after the same normalization on both sides (numbers, dates, times and money spelled out; punctuation, case, `o'clock` and `and` ignored; Dr./Mr./Mrs./Ms./vs. expanded). Whisper's own mistakes count too, so this is an upper bound on mispronunciations. Sentences the strict offline G2P refuses are counted separately, not scored.

| Category | Sentences scored | Render failures | Reference words | Word errors | WER | Sentences with 0 errors |
|---|---:|---:|---:|---:|---:|---:|
| plain | 20 | 0 | 186 | 0 | 0.0% | 20 |
| numbers | 15 | 0 | 127 | 0 | 0.0% | 15 |
| dates | 12 | 0 | 107 | 0 | 0.0% | 12 |
| times | 10 | 0 | 69 | 3 | 4.3% | 9 |
| currency | 8 | 0 | 66 | 0 | 0.0% | 8 |
| names | 15 | 0 | 106 | 11 | 10.4% | 11 |
| abbreviations | 12 | 0 | 71 | 0 | 0.0% | 12 |
| mixed | 8 | 0 | 117 | 6 | 5.1% | 6 |
| **ALL** | 100 | 0 | 849 | 20 | 2.4% | 93 |

## Sentences with errors or render failures

| id | Text | Whisper heard | Errors |
|---|---|---|---:|
| t05 | The last bus leaves at 23:45. | The last bus leaves at 2345. | 3 |
| m02 | Professor Chen teaches physics at the university. | Professor C.H.E.N. teaches physics at the university. | 4 |
| m09 | Anna bought a ticket to San Francisco. | Ana bought a ticket to San Francisco. | 1 |
| m11 | Kevin and Priya started a company in Seattle. | KEVIN and PROIA started a company in Seattle. | 1 |
| m15 | Grace read a poem by Emily Dickinson. | Grace Read a Poem by EMI-YDI Secanis O.N. | 5 |
| x04 | Mr. Patel bought 3 tickets for $45 each on 2026-05-09. | Mr. P-A-T-E-L bought three tickets for $45 each on May 9, 2026. | 5 |
| x07 | The 2nd meeting with Dr. Chen is at 11:15 a.m. | The second meeting with Dr. Chien is at 11.15 a.m. | 1 |
