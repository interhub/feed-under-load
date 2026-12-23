import asyncio


async def run() -> None:
    """Keep the worker process alive until it is stopped."""
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(run())
