"""Race primary and backup AI providers without allowing duplicate side effects."""

import asyncio


async def first_valid_response(primary_call, backup_call, delay_seconds=7):
    """Return (answer, provider); start backup on primary failure or after a delay.

    Provider callables must only perform network requests and return answer text.
    They must never send Telegram messages or mutate conversation memory.
    """
    tasks = {
        asyncio.create_task(primary_call()): "primary",
    }
    errors = []

    done, pending = await asyncio.wait(
        tasks,
        timeout=max(0.0, float(delay_seconds)),
        return_when=asyncio.FIRST_COMPLETED,
    )

    if not done:
        backup_task = asyncio.create_task(backup_call())
        tasks[backup_task] = "backup"
    else:
        primary_task = next(iter(done))
        try:
            answer = primary_task.result()
            if isinstance(answer, str) and answer.strip():
                for task in pending:
                    task.cancel()
                return answer.strip(), "primary"
            errors.append(ValueError("Primary provider returned an empty response"))
        except Exception as error:
            errors.append(error)
        tasks.pop(primary_task, None)
        backup_task = asyncio.create_task(backup_call())
        tasks[backup_task] = "backup"

    while tasks:
        done, _ = await asyncio.wait(
            tasks,
            return_when=asyncio.FIRST_COMPLETED,
        )
        # Prefer primary only when both complete in the same event-loop turn.
        ordered = sorted(done, key=lambda task: tasks.get(task) != "primary")
        for task in ordered:
            provider = tasks.pop(task)
            try:
                answer = task.result()
                if isinstance(answer, str) and answer.strip():
                    for other in tasks:
                        other.cancel()
                    return answer.strip(), provider
                errors.append(ValueError(f"{provider} provider returned an empty response"))
            except asyncio.CancelledError:
                raise
            except Exception as error:
                errors.append(error)

    raise RuntimeError("All NEXUS AI providers failed") from (errors[-1] if errors else None)
