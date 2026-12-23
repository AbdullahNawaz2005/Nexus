# Nexus design workflow

## Installation and native approval

Open the **Nexus repository root** as the Codex workspace and start a fresh session. Both skills resolve from root `.agents/skills`. The older frontend-local setup was left intact. The repository-root manifest is the intended hook entry point.

| Item | Installed value |
|---|---|
| Impeccable | 4.10.0, engine 0.1.27, `.agents/skills/impeccable` |
| Native hook manifest | `.codex/hooks.json`, Windows launchers for PostToolUse and Stop |
| Project enablement | `.impeccable/config.json`; local Impeccable consent recorded separately |
| Taste Skill | 2.5.1, `.agents/skills/design-taste-frontend`, source commit `6c0b5c78f5d31776e2210305abaa210cdc0030bf` |
| Tooling | Node 24.20.0 and Chrome 158.0.8127.36; Edge 158.0.4370.33 also detected |

If Codex prompts for workspace trust, review and trust this repository. In the Codex app open **Settings → Hooks**, or invoke **`/hooks`** in Codex CLI. Review the two Impeccable commands from the root manifest and approve **PostToolUse** and **Stop**. Then make a scoped UI edit with a matched tool and finish the turn. A clean Stop can be silent. Installed wiring, Impeccable's enabled status, and simulated event payloads establish local readiness. Automatic dispatch depends on Codex approval and remains unverified. The Taste Skill install provides its scripts and assets. This workspace uses Impeccable for native checks and invokes Taste scripts explicitly.

[Official Impeccable installation and trust instructions](https://impeccable.style/#install) · [Official Taste Skill installation](https://github.com/Leonxlnx/taste-skill#install)

## Repeat for design changes

1. Inspect the actual route, state, neighboring views, and existing components. Read root PRODUCT.md and DESIGN.md.
2. Use Taste Skill to plan hierarchy, typography, and layout for the specific user task. Use its assets only where they clarify the product. Corporate landing-page templates and decorative effects have little application to this research workspace.
3. Implement the smallest coherent improvement. Preserve research units and simulation and video behavior.
4. Triage Impeccable post-edit findings, then run one targeted detector pass if automatic feedback is unavailable. Review the Stop pass when supported.
5. Capture the affected state in Chrome at 1440 × 900 and 390 × 844, including loading, error, and populated states where applicable. Check keyboard focus and horizontal reflow. Use Taste's screenshot and copy tools for the relevant view.
6. Fix demonstrated issues. Repeat only the checks that the fix could affect. Run the frontend type check, tests, and production build before handing off.

From the repository root on Windows:

```powershell
$imp = '.agents/skills/impeccable/scripts/impeccable.cmd'
$taste = '.agents/skills/design-taste-frontend'
& $imp context --target frontend/src/main.tsx
& $imp hooks status
& $imp detect frontend/src
& $imp detect --viewport 390x844 'http://127.0.0.1:5184/#/simulation'
node "$taste/scripts/copy-lint.mjs" frontend/index.html --kind software
node "$taste/scripts/shoot.mjs" --url 'http://127.0.0.1:5184/#/simulation' --w 390 --out simulation-390.png --no-tiles
```

Impeccable also offers critique, audit, polish, and document playbooks. Taste includes software design planning, palette and type references, photo and icon workflows, consistency, performance, browser captures, and its finish gate. Treat kit-specific checks as diagnostics when reviewing an existing React workspace. The Taste layout checker exited with `r.sections is not iterable` on this app, so the responsive audit used Chromium screenshots and DOM measurements. Taste's screenshot tool succeeded, and copy lint reported zero failures and warnings for the exported Video Analysis DOM fixture. The installer displayed a Critical Risk rating from its Gen scanner. Verification used the inspected copy, screenshot, and layout scripts. The rating was not independently validated.

## Audit findings and verification

- The app renders Dashboard at its entry point. Other existing views are Video Analysis, Simulation, and Results. Comparisons appear under Results. There is no separate public landing page.
- The sidebar and mobile navigation expose the current view. Neutral surfaces, restrained olive accents, and text-labeled metrics fit the product. The legacy stylesheet has overlapping theme layers that complicate review. A full token cleanup is outside this audit.
- Simulation skipped a heading level and presented 9–10 px metric and time labels on mobile. The form heading is now level two and the identified labels are 12 px. The repeat detector scan retained one accent-border finding and cleared these text and heading findings.
- A populated Demo table called stopped time “average delay” and labeled a count as throughput. It now shows stopped time and completed trips. Row and column header scope are explicit, and small comparison headers were enlarged. The mobile table still fits at 390 px.
- The Real SUMO video preview message now recommends an H.264 MP4, consistent with the MP4-only job input. Browser fixtures exercised loading and failure on the live UI. A complete real-model analysis was outside this design check.
- Real SUMO comparison submitted two requests with HTTP 202 and rendered the matched API comparison from HTTP 200. Dashboard, Video Analysis, Simulation, empty Results, and populated results were rendered in Chromium at both widths, with no document-wide horizontal overflow observed.
- Type checking, all 24 frontend tests, and the production build passed. Direct synthetic hook payloads confirmed PostToolUse reports gradient text and Stop reports a deep-pass side-tab finding. The final Impeccable source scan still reports a side accent and an Inter advisory. Existing identity and broader CSS work account for leaving these observations open.
