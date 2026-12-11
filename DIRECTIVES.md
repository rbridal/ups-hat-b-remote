# ups-hat-b-remote — Directives

Pi agent that reads Waveshare UPS HAT (B) over I2C and publishes readings for HA.

## Ownership
- **Computa-Rob** owns this host UPS service. Masta-Rob only routes. Flag Rob only for policy changes.
- Before working on this project, read this file. Conflict = STOP and ask Rob. Safety always wins.

## Safety (always wins)
- Low-battery auto-shutdown changes need Rob's OK.
- No reporting passwords in git.

## Directives (priority order, highest first)
- Prefer ZeroTier for server-to-server reporting paths.
- Keep sensor parity with the local HAT integration where practical.

## Non-goals
- Not a full NUT/UPS management stack.

## Standing rules that apply here
- No secrets in git. Back up before editing on servers. Nothing deployed without Rob's OK.
- All questions and approval requests must be cards (RULES.md #12). Every card ends with “Let’s Discuss.”

## Change log
- 2026-12-05 — Masta-Rob — Initial DIRECTIVES.md (Rob's OK: yes).
- 2026-12-10 — Rob — Ownership to Computa-Rob.
