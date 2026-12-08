---
title: groundex demo
emoji: 📄
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
suggested_hardware: a10g-small
models:
- trebell/ministral3-8b-groundex
short_description: Document fields as JSON, each value with a verbatim quote
---

A live demo of [trebell/ministral3-8b-groundex](https://huggingface.co/trebell/ministral3-8b-groundex) (writeup:
[trebell/groundex](https://huggingface.co/spaces/trebell/groundex)). It runs on one GPU with vLLM, using the same
prompt and greedy settings as the evaluation (in vLLM's eager mode, for a shorter start). The Space sleeps after 30
idle minutes; when it wakes it loads the model again, shows the progress, and the first request waits for it.

Its GPU is paid from Hugging Face credits. A cost guard (`groundex/modal_jobs/demo_guard.py`, a Modal job every 10
minutes) pauses the Space after 3 hours awake in a row, after 15 awake hours before December 14 (until judging starts) and
after 30 awake hours from December 14. It runs on an A10G, or on an L4 when no A10G is free.

The example document is the EPA's sample leave and earnings statement, a public-domain specimen with fictitious data:
https://19january2021snapshot.epa.gov/sites/static/files/2019-02/documents/les_sample.pdf
