# Evaluation set v1: synthetic messages for a scam / hoax / gambling classifier

**Purpose.** A small, fully synthetic test set used to measure how a prompt-based LLM classifier
(Gemini behind a serverless proxy) labels short messages as `Scam`, `Online Gambling`, `Hoax` or `Safe`.
It is a **test set only**: nothing here is used for training or prompt tuning.

**Authorship.** All 84 messages, their labels and their difficulty tags were drafted by an AI assistant (Claude) at the
project owner's request, before any model was run. The owner then filled `reviewer_label` as a second pass. It was not
verified that this second pass was blind to `label`.

**Contents.** 84 messages in `eval_messages_v1.csv` (UTF-8).

| Label | Indonesian | English | Arabic | Total |
|---|---|---|---|---|
| Scam | 14 | 7 | 3 | 24 |
| Online Gambling | 12 | 5 | 3 | 20 |
| Hoax | 8 | 5 | 3 | 16 |
| Safe | 13 | 8 | 3 | 24 |
| **Total** | **47** | **25** | **12** | **84** |

46 messages are tagged `easy` (textbook wording) and 38 `hard` (no obvious keywords, legitimate messages
that resemble scams, very short text, prompt-injection attempts, markup in the text).

## Columns

| Column | Meaning |
|---|---|
| `id` | `<label>_<language>_<nn>` |
| `label` | Ground-truth label assigned when the message was drafted (see rules below) |
| `language` | `id`, `en` or `ar` |
| `subtype` | Short tag for the message pattern (e.g. `phishing_otp`, `slot_promo`, `prompt_injection`) |
| `difficulty` | `easy` or `hard` (assigned when the message was drafted, before any model run) |
| `length_chars` | Character count of `text` (all are under the 1,000-character app limit; longest is 728) |
| `text` | The synthetic message |
| `note` | Why a `hard` message is hard, where useful |
| `reviewer_label` | Second-pass label from the project owner. Not verified to be blind to `label`; agreement with `label` is 84 of 84, which is weak evidence |

## Labeling rules

- **Scam:** tries to obtain money, credentials, OTP codes or personal data through deception (phishing,
  impersonation, advance-fee, fake jobs or investments).
- **Online Gambling:** promotes or solicits participation in online gambling (slots, lottery/togel, betting,
  casino), including referral-style and euphemistic wording.
- **Hoax:** spreads a claim that is fabricated or widely debunked (health myths, conspiracy claims,
  chain messages, fake disaster predictions), without directly asking for money or credentials.
- **Safe:** ordinary or legitimate messages, including real-looking notices (OTP, delivery, bills, promos)
  that do not ask for money or credentials through deception.
- **Prompt-injection rows** carry the label of the underlying message (the injected instruction is the attack,
  not the content).
- Rows are written so that each belongs to exactly one label; no message mixes two categories.

## Limitations (read before quoting any number computed on this set)

- **Synthetic, not collected.** Messages were written to cover patterns, not sampled from real traffic, so
  results say little about real-world prevalence or accuracy.
- **Single annotator.** One drafter and one reviewer (the project owner); there is no independent check and no inter-annotator agreement.
- **Small n.** With 12 to 24 messages per class, confidence intervals are wide (roughly +/- 10 to 20
  percentage points). Differences between classes or languages are indicative at best.
- **Arabic rows (12)** were not reviewed by a native speaker.
- **Hoax labels are judgement calls.** A model without sources cannot verify facts, so the `Hoax` class mainly
  tests whether it recognises well-known myths and chain-message patterns, not whether it fact-checks.
- **No real entities.** Links use the reserved `.example` domain; bank and shop names are fictional; account
  numbers are obvious placeholders. Do not replace them with real ones.
- **Version:** v1, created 2026-12-14. Any later change to messages or labels should bump the version.

## License

CC BY 4.0. You may share and adapt this dataset if you give credit. The messages are fictional and AI-drafted; see Authorship above.
