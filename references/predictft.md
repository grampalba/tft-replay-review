# Compare fights in PredicTFT

1. Copy the [example input](../examples/boards.json) to a private output directory and enter the observed boards. Keep the first variant unchanged. Test one change at a time, starting with positioning, then craftable items, then units on the bench or in the shop. Keep the Bias selection out of item slots.
2. Generate links with `python -m tft_replay_review plan INPUT -o PLAN`. The unofficial link format was tested for Set 19 only. Have the user open each link in a new tab in [World Model](https://predictft.com/world-model/). Verify units, star levels, items, and orientation before starting. If a unit disappears, stop and check its ID against a link from the board editor.
3. Advance combat one second at a time. Record the final outcome and elapsed seconds. For another trial, focus the timeline, press Home, confirm it reads zero, and request a different outcome. Check the current controls if their labels change. Exclude reloads, mid-fight predictions, errors, and timeouts.
4. Start with a few trials per variant. Run more trials for promising changes and the baseline, keeping their totals equal. Pass completed outcomes to `compare` in board order. Use `-` if none finished. Use separate input files for different opponents and set `actual` to `?` for opponents the player never faced.
5. Treat the comparison as inconclusive unless a strict majority of baseline trials reproduce the recorded outcome. This is a basic consistency check. Small samples cannot establish causation.

Permission to automate PredicTFT has not been verified. Avoid internal APIs and automated clicks. If the site is unavailable, use only completed trials supplied by the user.
