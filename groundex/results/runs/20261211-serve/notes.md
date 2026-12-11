# Sources of two figures in the D42 entry (results/EXPERIMENTS.md)

- Eager mode. A deploy with CUDA graphs (2026-12-11, about 07:30 IST) failed at start-up on the L4; the container log
  (`modal app logs groundex-serve`) read: "ValueError: To serve at least one request with the model's max seq len
  (16384), (2.12 GiB KV cache is needed, which is larger than the available KV cache memory (1.97 GiB)." The engine
  has run in eager mode since.
- The first version's timeout. In the first separate review (2026-12-11, about 08:16 IST), one request through the
  published Try it page with the endpoint cold came back from the Lovable server route after 129.5 s as
  {"error": "The Modal endpoint answered with status 524."}: the route's call to the endpoint was cut off by the hosting
  in front of it. The endpoint has started the call and let the page poll since.
- The timings in page-test.json are the page's own: its browser timer from pressing Run, and the result line it
  shows, whose "waiting" figure is the endpoint's waited_seconds (from the start of the call to the start of
  generation: finding a GPU, starting the container and loading the model).
