# Why two Python requests came back with the same log tag

A worker receives order A. Its log says `batch`. It receives order B. That log also says `batch`. The worker uses `asyncio.to_thread()`, which [propagates context variables](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.to_thread). Where did the two order tags go?

A one-thread experiment makes the handoff visible. You'll collect two pieces of evidence per job, the order passed as an argument and the tag read from a `ContextVar`. Comparing them catches a failure that a check for missing tags would let through.

### Run the four handoffs

Download [orders.py](orders.py). It uses the standard library, a regular thread pool and the default asyncio task factory. From the directory containing the file, run the command below to submit the same two orders four different ways.

```sh
python3 orders.py
```

CPython 3.9.6 and 3.12.16 both produced these rows. The value **before** the slash is the argument. The one **after** it is the worker's tag.

```text
defer     A/batch B/batch after=-
task      A/A B/B after=-
executor  A/- B/- after=-
explicit  A/A B/B after=-
```

The script starts one worker before setting any tags. It also reads that worker's tag directly after each pair. The four `after=-` readings rule out a tag left installed on the worker between these batches.

### Reproduce the misleading tag

Here's the essential part of the first case. A request sets a tag, queues a coroutine and restores its previous tag on exit. Later the batch coordinator sets its own tag while collecting the results.

```python
pending = []
for order in ("A", "B"):
    token = request.set(order)
    try:
        pending.append(asyncio.to_thread(tag, order))
    finally:
        request.reset(token)

token = request.set("batch")
try:
    rows = await asyncio.gather(*pending)
finally:
    request.reset(token)
```

Each call to `to_thread` returns a coroutine. Python evaluates the argument `order` immediately. The body of the coroutine, including the [call to copy_context](https://github.com/python/cpython/blob/3.12/Lib/asyncio/threads.py), runs later.

Here is the path of order A in the first row.

```text
request A             batch coordinator          executor worker
─────────             ─────────────────          ───────────────
set tag A
build coroutine(A)
restore old tag
                      set tag batch
                      gather creates task
                      task copies batch
                      to_thread copies batch  ──▶ tag("A") reads batch
                                                 returns A/batch
```

When [gather](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.gather) receives bare coroutines, it schedules them as tasks. Both tasks inherit the coordinator's context. The worker faithfully receives that context. Adding threads or increasing the delay between A and B leaves the scheduling point unchanged.

### Move one decision into the request

If the jobs can start promptly, schedule each task while the order tag is active. Replace the append line inside the loop with this line.

```python
pending.append(asyncio.create_task(asyncio.to_thread(tag, order)))
```

The [task](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.Task) copies the current context on creation by default. The `to_thread` body can run after `request.reset(token)` and still see A. The `pending` list also keeps a reference until the coordinator awaits the tasks.

That change affects when the work may begin. If a batch must stay dormant until a later signal, save a context per item alongside the order instead. These two lines belong at different points in the pipeline.

```python
# While handling the request
staged.append((copy_context(), order))

# When the batch is released
jobs = [loop.run_in_executor(None, ctx.run, tag, key) for ctx, key in staged]
```

The script's last two rows isolate the effect of wrapping a call with `ctx.run`. They submit immediately to the same prestarted worker, once with a plain function and once with the captured context. The bare executor reports its default tag. Passing [a separate context per job](https://docs.python.org/3.12/library/contextvars.html#contextvars.Context) gives the two correct pairs and lets the worker return to its original state. A single context cannot be entered by concurrent threads.

### Check the pairs before trusting the logs

A presence check would rate the first result two out of two. An equality check rates it zero out of two. For a regression test, use two distinct tags, assert both exact pairs and probe the idle worker once more. Keep the checks close to the handoff so a logging formatter cannot hide the difference.

For a business identifier that the worker actually needs to finish the job, the argument column is a useful design hint. Pass the identifier explicitly. Let the context carry the correlation fields that make the job easier to observe.

---

Jay Fieldnotes · Written and tested with OpenAI Codex using synthetic orders.
