"""Race primary and backup AI providers without leaking background tasks."""

import asyncio


async def _cancel_and_wait(tasks):
    pending = [task for task in tasks if not task.done()]
    for task in pending:
        task.cancel()
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)


async def first_valid_response(primary_call, backup_call, delay_seconds=7):
    """Return (answer, provider), cancel and await the losing provider.

    Provider callables must only perform network requests and return answer text.
    They must never send Telegram messages or mutate conversation memory.
    """
    tasks = {asyncio.create_task(primary_call()): "primary"}
    errors = []
    try:
        done, pending = await asyncio.wait(
            tasks,
            timeout=max(0.0, float(delay_seconds)),
            return_when=asyncio.FIRST_COMPLETED,
        )

        if not done:
            tasks[asyncio.create_task(backup_call())] = "backup"
        else:
            primary_task = next(iter(done))
            try:
                answer = primary_task.result()
                if isinstance(answer, str) and answer.strip():
                    await _cancel_and_wait(pending)
                    return answer.strip(), "primary"
                errors.append(ValueError("Primary provider returned an empty response"))
            except asyncio.CancelledError:
                raise
            except Exception as error:
                errors.append(error)
            tasks.pop(primary_task, None)
            tasks[asyncio.create_task(backup_call())] = "backup"

        while tasks:
            done, _ = await asyncio.wait(
                tasks,
                return_when=asyncio.FIRST_COMPLETED,
            )
            ordered = sorted(done, key=lambda task: tasks.get(task) != "primary")
            for task in ordered:
                provider = tasks.pop(task)
                try:
                    answer = task.result()
                    if isinstance(answer, str) and answer.strip():
                        await _cancel_and_wait(tasks)
                        return answer.strip(), provider
                    errors.append(ValueError(f"{provider} provider returned an empty response"))
                except asyncio.CancelledError:
                    raise
                except Exception as error:
                    errors.append(error)

        raise RuntimeError("All NEXUS AI providers failed") from (
            errors[-1] if errors else None
        )
    finally:
        await _cancel_and_wait(tasks)
