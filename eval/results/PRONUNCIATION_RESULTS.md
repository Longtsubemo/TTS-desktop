# Pronunciation evaluation (Whisper round trip)

2026-12-02 · commit `2f961f9` · voice `af_heart` · faster-whisper 1.2.1 `small.en` int8 on CPU · 100 sentences · 235.9 s total.

WER = (substitutions + deletions + insertions) / reference words, after the same normalization on both sides (numbers, dates, times and money spelled out; punctuation, case, `o'clock` and `and` ignored; Dr./Mr./Mrs./Ms./vs. expanded). Whisper's own mistakes count too, so this is an upper bound on mispronunciations. Sentences the strict offline G2P refuses are counted separately, not scored.

| Category | Sentences scored | Render failures | Reference words | Word errors | WER | Sentences with 0 errors |
|---|---:|---:|---:|---:|---:|---:|
| plain | 20 | 0 | 186 | 0 | 0.0% | 20 |
| numbers | 15 | 0 | 127 | 0 | 0.0% | 15 |
| dates | 12 | 0 | 107 | 0 | 0.0% | 12 |
| times | 10 | 0 | 69 | 3 | 4.3% | 9 |
| currency | 8 | 0 | 66 | 0 | 0.0% | 8 |
| names | 11 | 4 | 77 | 1 | 1.3% | 10 |
| abbreviations | 12 | 0 | 71 | 0 | 0.0% | 12 |
| mixed | 6 | 2 | 90 | 0 | 0.0% | 6 |
| **ALL** | 94 | 6 | 793 | 4 | 0.5% | 92 |

## Sentences with errors or render failures

| id | Text | Whisper heard | Errors |
|---|---|---|---:|
| t05 | The last bus leaves at 23:45. | The last bus leaves at 2345. | 3 |
| m02 | Professor Chen teaches physics at the university. | *render failed: No offline pronunciation is available for 'Chen'. This engine does not use an online or eSpeak fallback.* | – |
| m09 | Anna bought a ticket to San Francisco. | Ana bought a ticket to San Francisco. | 1 |
| m11 | Kevin and Priya started a company in Seattle. | *render failed: No offline pronunciation is available for 'Priya'. This engine does not use an online or eSpeak fallback.* | – |
| m14 | Lucas moved to Toronto for a new job. | *render failed: No offline pronunciation is available for 'Lucas'. This engine does not use an online or eSpeak fallback.* | – |
| m15 | Grace read a poem by Emily Dickinson. | *render failed: No offline pronunciation is available for 'Dickinson'. This engine does not use an online or eSpeak fallback.* | – |
| x04 | Mr. Patel bought 3 tickets for $45 each on 2026-05-09. | *render failed: No offline pronunciation is available for 'Patel'. This engine does not use an online or eSpeak fallback.* | – |
| x07 | The 2nd meeting with Dr. Chen is at 11:15 a.m. | *render failed: No offline pronunciation is available for 'Chen'. This engine does not use an online or eSpeak fallback.* | – |
