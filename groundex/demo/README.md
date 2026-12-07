---
title: groundex demo
emoji: 📄
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
suggested_hardware: l4x1
models:
- trebell/ministral3-8b-groundex
short_description: Fill a field list from a document, each value with a verbatim quote
---

A live demo of [trebell/ministral3-8b-groundex](https://huggingface.co/trebell/ministral3-8b-groundex) (writeup:
[trebell/groundex](https://huggingface.co/spaces/trebell/groundex)). It runs on one GPU with vLLM, using the same
prompt and greedy settings as the evaluation. The Space sleeps when idle, so the first request after a pause waits
while the model loads.

The example document is the EPA's sample leave and earnings statement, a public-domain specimen with fictitious data:
https://19january2021snapshot.epa.gov/sites/static/files/2019-02/documents/les_sample.pdf
