---
name: pr-comments
description: Fetch and work through review feedback (conversation comments, reviews, and inline line-level comments) on a GitHub pull request. Use when the user wants to address or pull in PR review feedback, or says things like "check PR 3", "handle the review comments", or "address the PR feedback".
allowed-tools: Bash Read Edit Write
---

Work through the human review feedback on a pull request. This is the review half of the
human+AI loop (mirror of the `handoff` skill).

## 1. Resolve the PR number
- If the user provided a PR number (as an argument or in their message), use it.
- Otherwise detect the current branch's PR: `gh pr view --json number --jq '.number'`.
- If neither yields a PR, tell the user and stop. Do NOT guess a number.

## 2. Fetch ALL THREE kinds of feedback
(`gh` infers the repo from the remote; `{owner}/{repo}` placeholders resolve automatically.)

- Reviews + conversation comments:
  `gh pr view <n> --json url,reviews,comments --jq '{url, reviews:[.reviews[]|{author:.author.login,state:.state,body:.body}], comments:[.comments[]|{author:.author.login,body:.body}]}'`
- Inline (line-level) code comments — the important ones, NOT in the above:
  `gh api "repos/{owner}/{repo}/pulls/<n>/comments" --jq '.[]|{id:.id, author:.user.login, path:.path, line:.line, body:.body, in_reply_to:.in_reply_to_id}'`

Skip items that already have your reply threaded under them (an entry whose `in_reply_to`
points at a comment you have already answered) — only work UNRESOLVED feedback.

## 3. Triage and present
List every unresolved item as: `author · path:line · what they're asking`.
If there are zero unresolved comments, say so and stop — no invented work.

## 4. Address each item on THIS PR's branch
- Ensure you are on the PR's branch (`gh pr view <n> --json headRefName`). If not, check it out.
- **Change request** → edit the file, then `git commit` (reference the comment) and `git push`. The PR updates automatically.
- **Question, not a change** → answer it as a reply; do not edit code.
- Reply on the thread so the human sees the resolution:
  - inline reply: `gh api "repos/{owner}/{repo}/pulls/<n>/comments/<comment_id>/replies" -f body="..."`
  - general note: `gh pr comment <n> --body "..."`

## Rules
- Never force-push or rewrite shared history; only add commits to the PR branch.
- Address only what the comments ask. If a comment is ambiguous, ask the user rather than guessing (harness rule #3).
- After pushing, summarize which comments were addressed (with commit shas) and which need the user's input.
