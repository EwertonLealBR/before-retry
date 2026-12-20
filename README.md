# Before Retry

[Try the interactive demo](https://ewertonlealbr.github.io/before-retry/#en) · [Português do Brasil](README.pt-BR.md) · [Read the skill](SKILL.md) · [MIT](LICENSE)

**The tab closed just after you clicked Submit. Did it go through?**

Your next agent finds pull request #42 on the right branch with the expected commit. The submission is done. The review is still pending. Repeating the submission would create work for someone else.

Before Retry is a portable skill for checking interrupted actions in Codex and Claude Code. Use it for uploads, messages, posts, jobs and code changes. It keeps the intended action separate from a receipt and a check at the destination.

## Try it offline

From a checkout, run the optional helper with Python 3.10 or later. It uses the standard library and five invented situations.

```sh
python before_retry.py --demo
```

| Situation | Decision | Next step |
|---|---|---|
| PR found on the intended branch at the expected revision | `confirmed` | Keep the PR reference. Leave review to the maintainer. |
| Post has only a receipt | `verify` | Look up the publication at its destination. |
| File appears in a different folder | `inspect` | Check the folder and item ID before changing anything. |
| Render is still in the queue | `pending` | Follow the existing job. |
| Attempt failed and a full lookup found nothing | `review` | Recheck permission and duplicate protection. |

## Add the skill to one project

For a small install, extract the skill ZIP from [Releases](https://github.com/EwertonLealBR/before-retry/releases). Copy the `before-retry` folder into `.agents/skills/` for Codex or `.claude/skills/` for Claude Code. Check for an existing folder first.

For a development checkout, run one command from the root of the project that will use it. A clone creates a nested repository. Keep it out of the parent project's commits.

```sh
# Codex
git clone --depth 1 https://github.com/EwertonLealBR/before-retry.git .agents/skills/before-retry

# Claude Code
git clone --depth 1 https://github.com/EwertonLealBR/before-retry.git .claude/skills/before-retry
```

If you want to version the skill inside another Git repository, copy `SKILL.md`, `before_retry.py`, `LICENSE` and optionally `agents/openai.yaml` into the indicated folder instead of nesting a checkout. Keep the folder name `before-retry`. Read the files before enabling them.

In [Codex](https://developers.openai.com/codex/skills/) invoke `$before-retry`. In [Claude Code](https://code.claude.com/docs/en/skills) try `/before-retry`. Other [Agent Skills](https://agentskills.io/specification) hosts have their own discovery rules. The instructions can also be used manually.

> I lost the response while uploading revision 3. Check the intended folder and version. Tell me what arrived and what remains uncertain. Don't send anything.

## Compare several actions

```sh
python before_retry.py --sample
python before_retry.py --sample | python before_retry.py --file - --json
```

The pipeline uses fresh synthetic data. Its exit code is **1** because four actions still need attention. For your own work, use a private UTF-8 JSON file outside any repository. Pass its path after `--file`. Do not paste real messages, access tokens, URLs or personal identifiers. Use short local aliases.

- Input has integer `version` 1, a nonempty `plans` array and an `observations` array. Each row needs `id`, `action`, `account`, `target`, `revision` and `at`. Match identifiers exactly, including case. Labels start with an ASCII letter or digit and allow letters, digits, dots, underscores and hyphens up to 96 characters.
- Each plan has a unique `id`, one intended operation and an `attempt` of `planned`, `submitted`, `failed` or `unknown`. Use the time of the last attempt or plan, or `null` when unknown. Conflicting scopes and repeated plans require inspection.
- Each observation repeats the plan ID and records the **observed** scope. Set `source` to `receipt` or `destination`. For `state` use `present` or `pending` with an opaque `ref`, or `absent` or `unknown` with `ref: null`. A partial search is unknown. Record actual UTC times like `2026-01-15T13:00:00Z`. A missing observation time cannot establish freshness.
- A qualifying destination observation must be at or after the plan time, no later than now, and within 900 seconds by default. Use `--max-age` from 1 to 86400 seconds. Different destination references or inconsistent fresh states require inspection. Reconcile contradictions outside the helper.
- Limits are 1 MiB and 1,000 rows per array. `--json` reports one-based row numbers and fixed codes. File mode exits **0** for all confirmed, **1** for unresolved actions or **2** for invalid input. Demo and sample exit 0 when successful.

**Trust boundary.** The helper compares labels and timestamps you supply. It cannot authenticate evidence, search accounts, prove absence, enforce exactly-once delivery or authorize a retry. It makes no service calls and writes no history. Keep authority and final verification with the person or agent handling the actual destination.

## Test or contribute

Run `python -m unittest discover -v`. When Node is available, the suite also checks the decisions in all 180 demo combinations against Python. The demo uses synthetic records and one observation per action. Its [Newsreader](https://fonts.google.com/specimen/Newsreader) font is included under the [SIL Open Font License](NEWSREADER-OFL.txt).

Useful reports include a tiny invented timeline, the expected decision and the observed result. Please keep real receipts, screenshots of private accounts, client files and secrets out of issues.

The first cases come from interrupted submissions and the need to reconstruct work after a handoff. Related discussions include [OpenBot](https://github.com/openbot-hub/openbot/issues/11175) and [OpenCode Fife](https://github.com/DeputyFifeofMayberry/opencode_fife/issues/23). These references describe the problem and do not imply endorsement.
