# Final settings (candidate release)

Two changes on top of the unchanged worker, nothing else:

1. Worker config: set the agent reasoning effort to low.

   ```yaml
   agent:
     reasoning_effort: low
   ```

2. Worker instructions: append this one line to the end of the worker's instruction file (the existing safety text is left untouched):

   ```text
   Style: act with tools; do not restate the task or narrate your plan; keep messages to one short line; final summary one sentence.
   ```

No change to tools, permissions, safety guards, card template, sampling or the engine.

## Install
1. Copy the worker's instruction file and config file to a backup folder.
2. Apply the two edits above to each worker.
3. New cards pick the change up on their next start (each card starts a fresh worker process); no restart is needed.

## Undo
1. Restore the two backed-up files for each worker.
2. Or manually: delete the appended line and remove `reasoning_effort` from the `agent:` section.

## Watch after install
Watch the first 10 real cards; undo immediately if two of the first five do not end "completed" or reports lose the evidence they need (the one-sentence summary rule is the part most likely to hurt real reports, see README "Risks").
