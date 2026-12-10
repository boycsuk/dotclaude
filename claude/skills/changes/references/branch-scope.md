# The "this branch" scope

Shared by `/changes`, `/update-docs` and `/audit`. It covers the commits since
the branch left main plus whatever is still uncommitted: at merge time all the
work is committed, so the working tree alone shows nothing.

Run each step as an ordinary Bash call, one at a time, never as an injected
`!` block: any of them can fail (no `main`, HEAD on main itself, no commits
yet), and a failing injected command aborts the whole skill.

1. `git branch --show-current` and `git branch --list main master`. The default
   branch is `main` if it exists, else `master`. If neither exists, or the
   current branch IS the default branch, say so in one line and use the
   working tree only.
2. `git merge-base <default> HEAD` gives `<base>`. If it fails, say so and fall
   back to the working tree.
3. `git log --oneline <base>..HEAD` and `git diff --stat <base>...HEAD`.
4. `git diff <base>...HEAD -- ':(exclude)package-lock.json' ':(exclude)pnpm-lock.yaml' ':(exclude)yarn.lock' ':(exclude)bun.lockb' ':(exclude)*.lock' ':(exclude)go.sum'`

Files the branch added are in that diff in full; files still untracked appear
in no diff, so `Read` the ones that matter. Report which scope you covered.
