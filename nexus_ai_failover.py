"""Race primary and backup AI providers without leaking background tasks."""

import asyncio


async def _cancel_and_wait(tasks):
    all_tasks = list(tasks)
    pending = [task for task in all_tasks if not task.done()]
    for task in pending:
        task.cancel()
    # Gather completed tasks too: a simultaneous losing provider may already
    # have failed, and its exception must be retrieved to avoid task leaks.
    if all_tasks:
        await asyncio.gather(*all_tasks, return_exceptions=True)


async def first_valid_response(
    primary_call,
    backup_call=None,
    *extra_args,
    delay_seconds=7,
):
    """Return the first valid answer from an extensible provider chain.

    The primary gets a head start. All configured backups start after the delay
    or immediately when the primary fails. The current deployment configures
    Gemini as primary and Groq as its single backup; more backups can be added
    without changing the race/cancellation logic.

    Provider callables must only perform network requests and return answer text.
    They must never send Telegram messages or mutate conversation memory.
    """
    # Older call sites pass delay_seconds as the third positional argument.
    # New call sites may pass additional backup callables in that position.
    if extra_args and not callable(extra_args[0]):
        delay_seconds = extra_args[0]
        additional_backup_calls = extra_args[1:]
    else:
        additional_backup_calls = extra_args

    providers = [("primary", primary_call)]
    if backup_call is not None:
        providers.append(("backup", backup_call))
    providers.extend(
        (f"backup_{index + 2}", call)
        for index, call in enumerate(additional_backup_calls)
    )

    tasks = {asyncio.create_task(providers[0][1]()): providers[0][0]}
    errors = []
    try:
        done, pending = await asyncio.wait(
            tasks,
            timeout=max(0.0, float(delay_seconds)),
            return_when=asyncio.FIRST_COMPLETED,
        )

        if not done:
            for provider, call in providers[1:]:
                tasks[asyncio.create_task(call())] = provider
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
            for provider, call in providers[1:]:
                tasks[asyncio.create_task(call())] = provider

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
