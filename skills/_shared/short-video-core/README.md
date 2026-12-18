# Shared module installation

`short-video-core` is a shared reference module, not a standalone skill. Install it as a sibling of the two skills so both can read it by relative path.

Expected WorkBuddy layout:

```text
~/.workbuddy/skills/
├── _shared/short-video-core/CORE.md
├── book-distill/SKILL.md
└── oral-copy-rewrite/SKILL.md
```

When installing either skill from this repository, copy the shared folder as well. Do not rename `_shared`; the two skills refer to it as a sibling path.

The module contains only shared editorial principles. Each skill keeps its own workflow, source boundaries, account settings, length thresholds, scripts, and audit rules.
