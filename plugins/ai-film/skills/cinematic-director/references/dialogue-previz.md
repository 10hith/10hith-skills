# Directing a conversation with a rough voice track

Use this with the staged [Previz Dashboard](../adapters/previz-dashboard.md) route. The Ninja Loan film below is a worked timing study. What Muse made of it: [Muse findings](../adapters/muse.md).

## Before the camera moves

Write the line before the scene starts, even if the audience will never hear it. Resolve pronouns and give every listener a reason to care. For each person, write what they expect, which word changes that expectation and what we can actually see. A shoulder lift can carry a suppressed laugh when the face is off screen. Keep each actor on one performance clock across cuts.

## Put rough voices against the picture early

1. When the user wants ElevenLabs, use distinct voices and its timestamped dialogue output for a rehearsal. Keep the exact script, voice IDs, original take and alignment under the film’s audio folder. Use the account authorised for that project. Never put credentials in film files.
2. Listen through. Compare the decoded words to the script. Directions, pauses and chuckles can move the audible onset relative to the character timestamps. Use the waveform to locate gaps, then confirm by ear. A second speaker may enter before the first camera move has finished.
3. Split at quiet gaps. Move phrases to their acting cues and use small tempo changes only where needed. Check the stressed vowel against the jaw opening, the end consonant against the mouth closing, and where the listener stops laughing. Save the edit recipe separately from the take. Keep a silent picture master and a muxed dialogue review for the same revision.
4. Derive SRT cues from the **edited mix**. Split a line around a meaningful pause if a later phrase reveals the joke. Keep the subtitle off screen during the reaction. Match the WAV to the entire picture duration, including the quiet tail. For an extended reaction, hold the audio timing and extend the tail. No new voice generation is needed.

## Let the listener tell part of the story

- Try starting on silent listeners while the first speaker is heard off camera. Give each a different cue. Move to the speaker for the significant words. A brief camera stop makes a fast turn to the questioner legible.
- When the meaning depends on how a line is delivered, show the speaker saying it. A two-shot can carry opposing reactions. Cut in to the listener only after we see the contrast. Allow the smile to disappear in stages. When the reaction feels rushed, hold the shot that shows both people for longer. Do not add a close-up with a push to fill the time. Give the silence a question: one person does something the other must answer.
- Use the blockout to test expressions at delivery size. Anchor brows, eyes, lids and mouth to the head. Check collar clearance, both eyelines and the visibility of mouth corners. Describe the acting in observable terms. Label hand-keyed animation separately from measured facial capture.
- Check both sides of cuts, the middle of a whip, and the onset, peak and release of the reaction. Watch muted for clarity and with sound for timing. Report when only stills were checked. Verify frame count, clip duration and audio after muxing.

## Worked timing and handoff

In Ninja Loan v005, “Never asked” starts at 5.585 s. The table two-shot starts at frame 132 (5.500 s at 24 fps), two frames before the line. Daniel starts losing his smile in that shot. The cut to his face is frame 168 (7.000 s). The voice ends at 6.381 s and the picture at 8.500 s. Extending the ending preserved the earlier performance, but the added close-up was a mistake: it repeated a change already seen, lost Vince, and its push became an aimless zoom in the Muse take. v006 drops it, holds the two-shot and lets Vince offer a toast that Daniel does not answer.

Rebuild the model prompt from the selected cut, even when an older prompt already exists. Check who is visible on each line. Separate identity, set, props and performance references. For [Muse](../adapters/muse.md), specify whether the guide audio is rehearsal only or the final mix. If Muse generates voices, include the exact words and cue times in the prompt, keep the WAV for comparison, and request one audible rendition with no burned-in subtitles. A motion guide can leak blockout styling: weigh that before attaching it. Listing the WAV or guide for review does not attach it to the generator. Prepare the job with [issue-muse-job](../../issue-muse-job/SKILL.md), which gives every input a slot and checks it.
