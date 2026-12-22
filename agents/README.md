# TheChef agent team

Provider-neutral definitions of the AI agents that build TheChef. Shared project rules are in
`/AGENTS.md`. Each role's full definition is in `roles/`. Provider wrappers in
`.claude/agents/` and `.codex/agents/` only set the model and tool permissions, then point
at the role file here.

## Org chart

```
Owner (human)
└── CEO (main session)
    ├── Product lead ─────────── Nutrition specialist (reviewer, veto on nutrition and allergens)
    ├── Platform engineer
    ├── Backend engineer
    ├── Frontend engineer
    ├── QA specialist
    └── Release engineer
```

## Request flow

1. **Owner → CEO.** The owner describes what they want.
2. **Research.** The product lead studies competitors and technical options and writes a
   research note in `agents/research/` using `templates/research-note.md`.
3. **Decision point: approach.** The CEO shows the owner the recommendation. The owner picks.
4. **Spec.** The product lead writes a spec in `agents/specs/` using `templates/spec.md`.
   If it touches food data, goals, portions, allergens or AI nutrition prompts, the nutrition
   specialist signs off before build.
5. **Build.** Platform, backend and frontend engineers work in parallel, each in its own git
   worktree, each only in the folders their role owns.
6. **Test.** The QA specialist adds tests for every acceptance criterion, runs the full suite and
   checks the flow in the running app. Failures go back to the owning engineer.
7. **Nutrition review.** The nutrition specialist reviews any nutrition-related diff.
8. **Summary.** The CEO tells the owner what changed, the test results and any risks.
9. **Decision point: deploy.** Only after the owner says "deploy" does the release engineer
   commit, push, deploy and confirm the live health check.

## Permissions in plain terms

Role files describe permissions without provider tool names. Wrappers map them:

| Plain term | Meaning |
|---|---|
| read-only | read and search files, run read-only commands such as tests or `git log` |
| web research | search the web and read pages, within the "Web research limits" in `/AGENTS.md` |
| edit owned folders | create and change files, but only inside the folders the role owns |
| release | git commit and push, run `deploy/deploy.sh`, check the live site |

## Enforcement

`hooks/release_guard.py` blocks git commit, git push, `gh pr create` or `merge`, and
`deploy.sh` for every agent except `release-engineer`, including the main session. It is wired
up in `.claude/settings.json` and `.codex/hooks.json`. A new provider must wire it up too.

## Adding a provider or a role

- **New role:** write `roles/<role>.md`, add it to the table in `/AGENTS.md`, then add one thin
  wrapper per provider.
- **New provider:** add one wrapper per role that sets the model and tools and tells the agent to
  read `/AGENTS.md` and its role file first, and wire up `hooks/release_guard.py`. Never copy role text into a wrapper.
