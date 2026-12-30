# Any video model that takes a reference video

Use this until the model is known: `cine.py export PLAN --generator generic`. The brief that started this skill names a generator called "Run", which was never confirmed; it has no adapter.

- Send `conditioning.mp4` and the text of `prompt.txt`. Never `review.mp4` or `with-graphics.mp4`.
- Unknown until checked for the chosen model: longest clip, longest prompt, number of pictures, how it names them, price. Look them up; do not guess.
- To add a model: write a short guide here and a line in `generators.json` (`style` is `prose` or `sections`; `max_chars` is the longest prompt it takes well).

Give each input one job, and say in the prompt what to take from it and what not: one picture for who, one for where, the blockout for camera and timing.
