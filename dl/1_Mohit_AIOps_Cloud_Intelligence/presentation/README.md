# Cloud Telemetry Lab — animated presentation

**28 slides**, with detailed speaker notes and measured example outputs.

## Open it

Double-click **Cloud_Telemetry_Lab_Animated.html** and open it in Chrome, Edge,
Firefox or Safari. This is the self-contained version: the photograph, diagrams,
styles, data and slide runtime are embedded. No backend or internet is needed to
present it. The live-application link requires the project server on port 5001.

`index.html` is the folder-based version and needs `deck.css`, `deck.js` and `assets/`
next to it. Both versions contain the same presentation. Keep the full folder if
you want editable assets and the separate notes document.

## Present

| Control | Action |
|---|---|
| Right arrow / Space / Page Down | Next slide |
| Left arrow / Page Up | Previous slide |
| Home / End | First / last slide |
| N | Show/hide speaker notes |
| F | Full screen |
| A | Start/stop 12-second slide auto-play |
| R | Reading mode: all slides in a scrollable document |
| Escape | Close notes and stop auto-play/replay |
| Slide dropdown | Jump directly to a topic |

Form fields retain normal keyboard behavior. Auto-play stops when you navigate
manually or hide the tab. Animations respect the device's reduced-motion setting.
Use Reading mode on a phone or when reviewing detailed content.

Interactive examples:

- Slide 8: switch reference/memory increase and inspect saved CNN reconstructions.
- Slide 21: select ROC or precision–recall and choose any of seven models.
- Slide 24: animate the saved moving-window incident trace.

These examples display real saved model outputs. They **do not** execute a neural
model in the browser. The project's live model-comparison and replay tools run
inference on the backend. The server-room cover is an AI-generated illustration,
not a photograph of the student's equipment. The technical SVGs are authored diagrams.

## Speaker notes and PDF

Press N for notes on the current slide, or open **speaker_notes.html** to review all
28 explanations. Use **Print / PDF** to print the complete deck. Select landscape,
turn off browser headers/footers, and enable background graphics. Print CSS reveals
all slides, stops animations and restores full replay traces. The PDF will be static;
the HTML carries the animation and interaction.

## Recommended delivery

Allow 12–15 minutes for the main narrative, or 20–25 minutes when explaining all
model comparisons and research limitations. Leave extra time for the live app demo.
Prepare the backend separately with `Restart_Demo.command`; rehearse switching
between the deck and the working application before presenting.

## Rebuild

From the project folder:

```sh
.venv/bin/python src/build_presentation.py
```

Or run `src/generate_report.py` to regenerate both reports and the animated deck.
The builder reads measured artifact JSON and saved checkpoints. It does not retrain
models. The cover image and editable runtime/styles remain project assets.

See `assets/ASSET_NOTES.md` for image provenance and the exact generation prompt.
Browser rendering and PDF export could not be inspected in the development sandbox
because Chrome launch is blocked; control behavior and artifact consistency have
separate automated checks.
