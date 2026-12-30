# Shared shell audit

The shell uses vermilion for actions and sand for surfaces. The values below are WCAG relative-luminance ratios from the shipped light and dark tokens, rounded to two decimals. Generated apps can supply their own palette through the same variables; these measurements are for the default shell.

## Six states

| State and non-color cue | Foreground / background | Light | Dark |
|---|---|---:|---:|
| Primary: solid button | `--ui-on-action` / `--ui-action` | 5.60:1 | 6.66:1 |
| Link: text label | `--ui-link` / `--ui-surface` | 6.93:1 | 6.96:1 |
| Error: filled exclamation and surface | `--ui-danger` / `--ui-danger-soft` | 6.43:1 | 6.20:1 |
| Warning: start rule and triangle | `--ui-warning` / `--ui-warning-soft` | 6.01:1 | 6.68:1 |
| Success: checked completion | `--ui-success` / `--ui-success-soft` | 6.45:1 | 6.50:1 |
| Focus: offset 2px outline | `--ui-focus` / `--ui-ground` | 12.11:1 | 13.60:1 |

## Twelve shell pairs

| Usage | Foreground / background | Light | Dark |
|---|---|---:|---:|
| Page text | `--ui-ink` / `--ui-ground` | 12.11:1 | 13.60:1 |
| Card text | `--ui-ink` / `--ui-surface` | 13.15:1 | 12.06:1 |
| Raised panel text | `--ui-ink` / `--ui-raised` | 11.03:1 | 9.97:1 |
| Page metadata | `--ui-muted` / `--ui-ground` | 5.63:1 | 8.02:1 |
| Card metadata | `--ui-muted` / `--ui-surface` | 6.11:1 | 7.11:1 |
| Raised metadata | `--ui-muted` / `--ui-raised` | 5.13:1 | 5.88:1 |
| Card link | `--ui-link` / `--ui-surface` | 6.93:1 | 6.96:1 |
| Primary label | `--ui-on-action` / `--ui-action` | 5.60:1 | 6.66:1 |
| Error message | `--ui-ink` / `--ui-danger-soft` | 11.74:1 | 10.31:1 |
| Warning message | `--ui-ink` / `--ui-warning-soft` | 11.78:1 | 9.57:1 |
| No-key badge | `--ui-warning` / `--ui-warning-soft` | 6.01:1 | 6.68:1 |
| Success note | `--ui-success` / `--ui-success-soft` | 6.45:1 | 6.50:1 |

## Type inventory

Each declaration maps to a named token; these counts include declarations that scale with the app's accessibility setting. Reading mode can still choose its own answer size. A zero-size input or label is a control that replaces native text with a separate visible label, not a type step.

| Stylesheet | Meta 12 | Label 13 | Body 15 | Section 18 | Title 24 | Hero 34 | Reading override | Zero |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `style.css` | 92 | 77 | 44 | 16 | 7 | 14 | 2 | 0 |
| `designsystem.css` | 14 | 13 | 15 | 3 | 3 | 6 | 0 | 0 |
| `settings.css` | 99 | 104 | 49 | 9 | 17 | 6 | 0 | 1 |
| `builderstudio.css` | 54 | 28 | 15 | 9 | 5 | 3 | 0 | 1 |

## Cascade and layout

Each page links one entry that loads the shared layer order and its page-only assets. Put palette and type values in tokens, defaults in base, reusable controls in components, screen-specific rules in surfaces, and visibility or accessibility rules in utilities. The CSS budget runs in the unit CI job and counts stylesheet and inline style lines and priority declarations.

Component spacing uses the 4/8/12/16/24/32 steps; fluid page constraints, touch targets, icon dimensions and explicit reading options are independent. Status slots use a reserved line, and toast notices are anchored outside the layout. The icon map contains UI glyphs; configured avatar and gallery illustration art are not controls.

