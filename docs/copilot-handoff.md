# GitHub Copilot task handoff

This repository can launch GitHub Copilot cloud-agent tasks from issues created by the repository owner. The handoff runs in GitHub Actions, so the development computer does not need to stay online and ChatGPT does not need a custom write-enabled MCP connector.

## One-time setup

1. Merge the reviewed `automation/copilot-issue-handoff` pull request into the repository's default branch, `main`. The issue workflow only runs after it exists on the default branch.
2. Create a fine-grained GitHub personal access token for resource owner `tyhuri`, limited to this repository. GitHub's Copilot assignment API requires a user-to-server token. Give the token:
   - Metadata: read
   - Actions: read and write
   - Contents: read and write
   - Issues: read and write
   - Pull requests: read and write
3. In **StoryTellingEngine → Settings → Secrets and variables → Actions**, create a repository secret named `COPILOT_ASSIGNMENT_TOKEN` and paste the token there. Never put the token in an issue, chat, workflow file, or commit.
4. Confirm Copilot cloud agent is enabled for the repository and the account has a paid Copilot plan.

The token is used only by the handoff workflow to verify the issue/base branch and assign `copilot-swe-agent[bot]`. The workflow is restricted to issues opened by `tyhuri` with the routing marker. It does not check out or execute issue content, print the token, retry submissions, merge pull requests, or write to application files itself. GitHub's assignment endpoint is in public preview; permissions and request details may change.

## Submit a task from ChatGPT

Use the existing GitHub connection to create an issue in `tyhuri/StoryTellingEngine`. The issue author must be `tyhuri`. Start the body with a routing marker containing an existing base branch:

```text
<!--copilot-task base=cleanup/rc1-structure-and-naming-->

## Task
Describe the requested change and expected outcome.

## Constraints
- Work in Copilot's own branch.
- Open a pull request against the named base branch.
- Do not merge.
- Commit each coherent change and report checks and any failures.
```

Supported base branches are verified against GitHub when the task is submitted; common choices include `main`, `release/prep-v1.0`, `develop`, and `cleanup/rc1-structure-and-naming`. Use the branch that should receive the eventual pull request. The workflow skips issues without the marker or not authored by `tyhuri`.

GitHub Actions assigns the issue to Copilot. The assignment is idempotent for reruns: if Copilot is already listed as an assignee, the workflow skips another submission. Copilot works remotely and opens a pull request against the requested base. Review the issue, Copilot activity, pull request, and checks in GitHub; merging remains a separate owner decision.

## Troubleshooting

- **Workflow skipped:** confirm the issue was opened by `tyhuri` and its first line exactly matches `<!--copilot-task base=BRANCH-->`.
- **Secret missing:** add or correct `COPILOT_ASSIGNMENT_TOKEN` in repository Actions secrets.
- **Branch not found:** use an existing branch name exactly.
- **Copilot unavailable or assignment rejected:** check the repository's Copilot cloud-agent setting, paid Copilot access, token permissions, and the GitHub Actions run log. Do not retry until the issue's assignee state is checked.
