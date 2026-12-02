# Privacy

EmotiTrack handles sensitive personal writing. The design default is that
**nothing leaves the user's private space unless the user explicitly chooses it.**

## Principles

1. **Private by default.** Journal entries, analyses and themes are visible only
   to their owner. Queries always filter by the authenticated user; requests for
   another user's resource return 404 so existence is not revealed.
2. **Explicit, granular sharing.** A user shares with one named therapist by
   selecting any of: Emotion trends, Recurring themes, Weekly summary, Selected
   journal entry (individually chosen), plus an optional note. The API rejects a
   share unless `confirm: true` is sent, and the UI requires a confirmation tick.
3. **Minimum necessary.** A therapist sees only the snapshot sections they were
   sent. There is no endpoint that lets a therapist list or read journals.
   Raw journal text appears only for entries the user individually selected.
4. **Clear provenance.** Every shared section is labelled `ai_generated`
   ("AI-generated insight: predictions may be incorrect and are not a diagnosis")
   or `user_written`. Demo results are flagged as such.
5. **Revocable.** The owner can revoke a share at any time; it disappears from the
   therapist's view immediately.
6. **Deletion.** Deleting an entry deletes its analysis. Deleting a user cascades
   to entries, analyses, themes and shares.

## Data flows to third parties

| Data | OpenAI | Pinecone |
| --- | --- | --- |
| Knowledge-base articles | Embedded (if OpenAI embeddings are chosen) | Stored |
| Chat messages | Sent (after input safety check) | Never |
| Aggregated patterns (dominant emotion, theme labels, trend sentence) | Sent only if the user leaves "use my patterns" on | Never |
| Raw journal text | **Not sent** for summaries; not embedded | **Never** |

Local models (BERT, sentence-transformers) run on the server, so emotion
classification and theme detection do not send text to third parties. Review
OpenAI's data-usage terms before deployment.

## Logging

Logs record method, path, status, duration, ids and safety categories. They never
contain passwords, tokens, API keys, journal content or chat messages.

## Not a clinical tool

EmotiTrack is informational. It does not diagnose, it is not a therapist and it
is not a crisis service. Deployments handling health data should review local
law (for example India's DPDP Act 2023, GDPR or HIPAA), obtain informed consent,
and define retention periods.
