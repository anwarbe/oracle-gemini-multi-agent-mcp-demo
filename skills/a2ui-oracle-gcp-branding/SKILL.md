---
name: a2ui-oracle-gcp-branding
description: >
  A2UI v0.9 UI & Vega-Lite v5 charting specification combining Oracle Brand Guidelines
  (Oracle Redwood) and Google Cloud Visual Identity colors for Gemini Enterprise.
  Use whenever rendering charts, tables, KPI cards, DML mutation receipts, or side-panel
  canvases in Gemini Enterprise.
---

# A2UI v0.9 & Dual Brand (Oracle Redwood × Google Cloud) Visualization Skill

## 1. Dual Brand Color Tokens
All visualizations and A2UI v0.9 surfaces combine [Oracle Brand Guidelines](https://www.oracle.com/a/ocom/docs/oracle-brand-guidelines.pdf) and the [Google Cloud Color Palette](https://partnermarketinghub.withgoogle.com/brands/google-news/visual-identity/color-palette/):

- **Oracle Redwood Primary**:
  - Oracle Red: `#C74634`
  - Oracle Bark (Dark Charcoal Typography & Axes): `#312D2A`
  - Oracle Warm Neutral Surface: `#F9F8F6`
  - Oracle Slate Subtitle: `#595959`
- **Google Cloud Primary**:
  - Google Blue: `#4285F4`
  - Google Green: `#34A853`
  - Google Yellow: `#FBBC04`
  - Google Red: `#EA4335`
- **12-Color Harmonized Vega-Lite Categorical Sequence**:
  `["#4285F4", "#C74634", "#34A853", "#FBBC04", "#EA4335", "#9334E6", "#00ACC1", "#E37400", "#1A73E8", "#188038", "#C5221F", "#312D2A"]`

## 2. Strict Gemini Enterprise A2UI v0.9 Compliance Rules
1. **Catalog URI**:
   Always set `createSurface.catalogId` to:
   `https://www.gstatic.com/vertexaisearch/a2ui/v0_9/gemini_enterprise_composite_catalog.json`
2. **Closed `usageHint` Enum on `MaterialText`**:
   Permitted values: `h1`, `h2`, `h3`, `h4`, `h5`, `subtitle1`, `subtitle2`, `body1`, `body2`, `caption`.
   **Never** use `h6` (map to `subtitle2`).
3. **No Markdown Headings Inside `MaterialText`**:
   Strip leading `#` characters whenever `usageHint` is set.
4. **Canvas Child Rule**:
   When root component is `Canvas`, its `children` list must contain a single `MaterialColumn` (`justify: "start"`).
5. **Looker Studio `RichTable` Rule**:
   Always include `"spec": {}` inside `tableData` and coerce numeric strings to native `int` or `float`.
6. **Wire Format**:
   Wrap the JSON array of v0.9 messages inside `<a2a_datapart_json>...</a2a_datapart_json>` with `part_metadata={"mimeType": "application/json+a2ui"}`.
