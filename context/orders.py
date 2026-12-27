"""Show when asyncio captures a request tag. No external dependencies."""
import asyncio
import sys
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar, copy_context

request = ContextVar("request", default="-")


def tag(order):
    return order + "/" + request.get()


async def record(strategy):
    loop = asyncio.get_running_loop()
    pending = []
    for order in ("A", "B"):
        token = request.set(order)
        try:
            if strategy == "defer":
                job = asyncio.to_thread(tag, order)
            elif strategy == "task":
                job = asyncio.create_task(asyncio.to_thread(tag, order))
            elif strategy == "executor":
                job = loop.run_in_executor(None, tag, order)
            else:
                job = loop.run_in_executor(None, copy_context().run, tag, order)
            pending.append(job)
        finally:
            request.reset(token)

    token = request.set("batch")
    try:
        return await asyncio.gather(*pending)
    finally:
        request.reset(token)


async def main():
    loop = asyncio.get_running_loop()
    loop.set_default_executor(ThreadPoolExecutor(max_workers=1))
    # Start the one worker with the default tag, before processing any order.
    original = await loop.run_in_executor(None, request.get)
    assert original == "-"
    expected = {"defer": ["A/batch", "B/batch"], "executor": ["A/-", "B/-"]}
    for strategy in ("defer", "task", "executor", "explicit"):
        rows = await record(strategy)
        after = await loop.run_in_executor(None, request.get)
        print(f"{strategy:9}", *rows, "after=" + after)
        assert rows == expected.get(strategy, ["A/A", "B/B"])
        assert after == request.get() == "-"


if __name__ == "__main__":
    print("Python", sys.version.split()[0])
    asyncio.run(main())
