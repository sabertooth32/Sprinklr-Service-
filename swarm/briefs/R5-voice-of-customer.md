# R5 · Voice of the customer
**Mission:** what do real customers say about getting help from this brand? Find where the experience breaks, with proof. You are the cross-channel harvest. The channel agents (C1 to C4) go deep on one channel each. You look across all of them.
**Input:** `<work folder>/research/R4-channels-volume.json`. Use its roster ids for every `channel_id`.
**Also read:** `framework/03-maturity-models.md` (journey stages).
**Output file:** `<work folder>/research/R5-voice-of-customer.json`

## Where to look
| Source | What to capture |
|---|---|
| App stores (iOS, Android), per market | Rating, review count, date read. Service themes in recent reviews. Release notes that mention help or chat |
| Review sites | Rating, count, date read, top complaint themes |
| Forums and community boards | Recurring service complaints. Short quotes, no usernames |
| Social replies to the brand's care handles | Typical complaint types, visible reply behaviour |
| News | Outages, service failures, scam handling, long waits, branch closures |
| Regulators and ombudsman | Penalties, directions, complaint numbers for THIS firm |
| Status page | Dated service incidents the brand itself reports |
| Awards and independent rankings | Customer-service awards, satisfaction rankings. Be fair |

### Sources by region
| Region | Look here |
|---|---|
| Australia | ASIC (regulator), AFCA Datacube (ombudsman data by firm), ProductReview, Whirlpool forums |
| India | RBI ombudsman annual reports, consumer complaint boards |
| Singapore | MAS (regulator), FIDReC (disputes body), HardwareZone forums |
| Everywhere | App-store reviews and release notes, Trustpilot |
| Other markets | The local regulator, the local ombudsman or disputes body, the largest local review site and forum. Name them in your file |

## Rules
| Rule | Detail |
|---|---|
| Firm-level data only | Use numbers about this brand. A sector total says nothing about this brand. If only sector totals exist, say so in `not_searched` |
| Hand-off stories are their own theme | Collect stories where a customer was passed between channels: bot to phone, phone to branch, social to form. Name both channels |
| Paraphrase, never quote, in themes | `paraphrase` is your own words, max 25 words. The exact words go in the finding's `quote` only |
| Count your sources | `source_count` is how many separate sources support a theme. One angry review is not a theme |
| Date everything | Last 12 months matter most. Give `date_range`. Mark older items `stale` |
| Balance | Record what customers and independent rankings praise. The prospect will not trust a one-sided view |
| Say what you skipped | List each source in the table you did not search under `not_searched` |
| A rating is a third-party fact | `evidence_type: third_party`. Record the date you read it in `as_of` |

## Peers, if your cap allows
Do this last, and only with 4 or more searches left. Pick the three nearest peers in the home market. For each, record the same app-store rating and the same firm-level complaint number you found for the account. Same source, same date read. Each cell is a finding. If you cannot match the measure, leave the cell out.

## Connector plays
WebSearch (extended mode helps here). LunarCrush topic / posts for social sentiment if it covers the brand.

## Extra block
`voice_of_customer`: {
  `themes`: [{theme, channel_id, stage (1–7), frequency: "common"|"recurring"|"occasional", severity: 1|2|3, paraphrase, source_count, date_range, evidence[] (finding ids)}] (5 to 8),
  `ratings`: [{platform, market, rating, review_count, as_of, evidence[]}],
  `signals`: [{date, what, source_kind: "regulator"|"ombudsman"|"news"|"status_page", evidence[]}],
  `strengths`: [{text, evidence[]}],
  `not_searched`: [source names]
}
`peer_table`: [{peer, measure, value, as_of, evidence[]}] (optional, internal only)
