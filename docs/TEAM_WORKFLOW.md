# Working on this repository as a team

Nobody changes `main` directly. You work on your own branch, your computer checks the work before
every push, GitHub checks it again, and the owner approves it.

```
your branch -> checks on your computer -> push -> pull request -> checks on GitHub -> owner approves -> main
```

## Set up once (about 15 minutes)

1. Install Git, Python 3.11 and Node 22.
2. Install Claude Code from https://claude.com/claude-code (the Windows installer, or the editor
   extension) and sign in with your own account: run `claude` once.
3. Accept the GitHub invitation with **your own** GitHub account.
4. In PowerShell:

   ```powershell
   git clone https://github.com/rankunoai-dev/content-processor.git
   cd content-processor
   .\scripts\bootstrap.ps1
   ```

   It must end with "Guard switched on". Run it again whenever `constraints.txt` changes.

A branch made before 14 December 2026 does not contain the checks yet: run
`git fetch origin; git merge origin/main` on it first. **A checked push always ends with
`GUARD: passed.`** If you do not see that line, nothing was checked: run `bootstrap.ps1` again.

## Every day

```powershell
git switch main; git pull                # start from the newest main
git switch -c feat/short-name            # your own branch, one task per branch
# ... work, then:
git add <the files you changed>
git commit -m "What changed and why"
git push -u origin feat/short-name       # the checks start by themselves
```

Then open a pull request on GitHub. If GitHub says the branch is out of date:
`git fetch origin; git merge origin/main`, then push again.

To run the checks without pushing (commit first): `python -m scripts.guard.gate check`.

## What is checked

| When | What | Time |
|---|---|---|
| Commit | not on `main`; no keys, client data, scraped data or merge conflicts | 2 seconds |
| Push | **Rules:** the above for every commit, plus 5 MB a file and the test coverage floor | seconds |
| Push | **Build pipeline**, on a clean copy of what you push: format, lint, types, all tests with 85% coverage, and the web app's types, tests and build when `webui/` changed | 5 to 15 minutes |
| Push | **Reviewer agents**, at the same time as the build | 5 to 10 minutes |
| Pull request | the rules and the build again on GitHub, and the reviewers when the owner switched them on | 10 minutes |

The reviewer agents are four separate Claude reviewers that can only read. They use your own
Claude account:

| Reviewer | Looks for |
|---|---|
| `guard-correctness` | wrong results, crashes, broken callers |
| `guard-security` | leaks, missing sign-in checks, injection |
| `guard-data-safety` | lost code, deleted or corrupted files and stored data |
| `guard-tests-rules` | missing or weakened tests, project rules |

A fifth, `guard-verifier`, tries to disprove everything that would stop you, so false alarms are
dropped.

Content that passed is remembered: pushing it again does not repeat the work.

## What the words mean

| Word | What to do |
|---|---|
| `PASS` | nothing |
| `WARN` | read it; fix it if it is right. It does not stop the push |
| `FAIL` | the push stopped. Fix the cause, commit, push again |
| `OWNER` | you may push, but only the owner can let this into `main` (the guard, the build, the deployment, many deleted files, an emptied file). If you did not mean to change that file: `git checkout origin/main -- <file>`, commit |

Help:

- **"looks like a real password or key":** put it in `.env`. If you already committed it, tell the
  owner: the key must be replaced, deleting the line is not enough.
- **"in commit abc123":** an earlier commit of yours holds the file. Ask for help before you rewrite
  commits.
- **A reviewer is wrong:** explain it in a comment next to the code and push again, or ask the owner.
- **"cannot be read as text":** save the file as UTF-8 (in VS Code: the encoding in the bar at the
  bottom). PowerShell's `>` writes another encoding.
- **"Claude Code was not found" or a sign-in error:** install it and run `claude` once.
- **A test fails that you did not touch:** the gate already tried it a second time. Merge the
  newest main, close heavy programs and push again.

## Never

- `--no-verify`, a force push, or switching the hooks off. GitHub checks everything again, so it
  gains nothing and everybody sees it.
- Commit `.env`, keys, client workbooks or anything from `app_data/`.
- Make a test weaker so that it passes.

## For the owner

The checks on a computer can be skipped by somebody who wants to; that is how git works. What
cannot be skipped is GitHub's protection of `main`, and it must be switched on once:

1. Merge this into `main`. The checks on GitHub are read from there.
2. **Settings -> Rules -> Rulesets -> New ruleset -> Import a ruleset**, once for each file in
   `.github/rulesets/`. This needs a public repository, or GitHub Pro for a private one.
   - `main-pull-requests.json`: only reviewed pull requests with all checks green. Administrators can
     pass it.
   - `main-history.json`: nobody, not even you, deletes or rewrites the history of `main`.
3. **Settings -> Collaborators:** invite each person's own account. On a personal repository a
   collaborator can write but is never an administrator. Never share the owner's account or token:
   whoever has it passes everything.
4. On your own computer: `git config core.hooksPath .githooks` and `git config guard.owner true`.
   Your pushes to `main` are then allowed, after the same checks.
5. Reviewer agents on GitHub (recommended, paid per use through an API key):
   - **Settings -> Environments -> New environment** `ai-review`; under deployment branches allow
     only `main`; add the secret `ANTHROPIC_API_KEY`. Set a monthly limit on that key.
   - **Settings -> Secrets and variables -> Actions -> Variables:** `AI_REVIEW` = `on`.
   - While it is off, GitHub shows `ai-review` as skipped and counts that as passed: the reviewers
     then run only on each person's computer.

To approve: read the pull request, check that every box is green, approve, merge. A red `policy`
check means the change touches something only you should change; read it closely before you use
your administrator right to merge it.

What GitHub cannot do is refuse a push to somebody's own branch because a check failed. A person
who skips the checks can still put broken code on their own branch; it stays there.

To change a rule or a reviewer: `scripts/guard/policy.py` and `.claude/agents/guard-*.md`, by pull
request. They take effect when they are on `main`.
