# Live spoken evaluation: summary (2026-11-30)

Ten spoken tests on the web page (`eval/voice_tests.json`), live Facebook Marketplace (Detroit),
65 listings per search, Gemini 4 Argon on Vertex AI, Groq Whisper, Edge-TTS. Labels: Gaurav
and Pablo, each on their own, on each test's spoken picks and the two baselines' picks
(`eval/PREREG.md`, amendments 2 and 3). Where they disagreed (26 answers), the listing counts
as undecided. Per-test tables: `scores.md`; per-run details: each run folder.

## The recommendations

| | System | Cheapest listing naming the card | First result naming the card |
|---|---|---|---|
| Top pick acceptable | 6 of 7 tests with a pick | 1 of 10 | 1 of 10 |
| Any spoken pick acceptable | 7 of 7 | | |
| Scam among the picks | 0 of 10 | | |
| Wrong card among the picks | 1 of 10 (M Charizard EX for a Base Set Charizard) | | |

In 3 tests (Base Set Pikachu, Charizard ex 151, Pikachu VMAX) nothing acceptable was found
and no pick was labelled acceptable.

## By voice (41 spoken turns, 45 in all)

- **Hearing:** word error rate median 0.14, mean 1.23. 10 of 32 scripted lines were heard
  word for word, and 9 had a rate over 0.5. Most of those are Whisper inventing text for short
  or quiet clips: "Yes." became "5.8.7.20", "Pesca.", "Pokémon card. Pokémon card." or a run of
  made-up card names. The card-name vocabulary prompt seems to feed this. All 41 were
  transcribed by Groq (median 0.8 s).
- **Understanding:** 26 of 34 scripted lines were understood as expected (state, card, set,
  budget, condition, ...). 11 turns were in the tester's own words.
- **Changes mid-conversation:** budget, card and condition changes at the read-back and after
  the results mostly worked. Not handled: a card change at the read-back (Blastoise), a price
  question after the results (Charizard ex 151), a budget after the results (Lugia) and a
  change of buyer type (Rayquaza).
- **Replies right** (the speaker's judgment): 38 of 41.
- **Waiting** (medians, from the end of speech): transcript on screen 0.8 s; reply starts 9.4 s
  without a search (5.6 s of system time), 84 s with a new search (81 s of system time, about
  50 s of it the Apify scrape).

## Cost and time

- LLM: $0.63 for 86 calls.
- Apify: $7.29 recorded, but Apify billed more for the first search ($0.79 against $0.48
  recorded), so check the Apify console.
- 55 minutes of conversation.

## Limits

- 10 tests, one run each: descriptive only.
- Only the picks and baselines were labelled, so missed listings, wrong drops and coverage are
  not reported.
- The page's "first sound during a search" timing was not recorded.
- Whisper's mishearings in test 1 sent its search to "pokemon charizard pobese set", which
  the tester confirmed at the read-back.
