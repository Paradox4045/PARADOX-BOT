import asyncio
import unittest

from nexus_ai_failover import first_valid_response


class NexusAIFailoverTests(unittest.IsolatedAsyncioTestCase):
    async def test_fast_primary_wins_without_calling_backup(self):
        backup_called = False

        async def primary():
            return "Gemini"

        async def backup():
            nonlocal backup_called
            backup_called = True
            return "Groq"

        answer, provider = await first_valid_response(primary, backup, 0.01)

        self.assertEqual((answer, provider), ("Gemini", "primary"))
        self.assertFalse(backup_called)

    async def test_backup_wins_when_primary_exceeds_delay(self):
        async def primary():
            await asyncio.sleep(0.15)
            return "Gemini"

        async def backup():
            await asyncio.sleep(0.01)
            return "Groq"

        answer, provider = await first_valid_response(primary, backup, 0.02)

        self.assertEqual((answer, provider), ("Groq", "backup"))

    async def test_primary_failure_starts_backup_immediately(self):
        async def primary():
            raise RuntimeError("Gemini unavailable")

        async def backup():
            return "Groq"

        answer, provider = await first_valid_response(primary, backup, 1)

        self.assertEqual((answer, provider), ("Groq", "backup"))

    async def test_additional_backup_provider_can_be_registered(self):
        async def fail_primary():
            raise RuntimeError("primary unavailable")

        async def fail_backup():
            raise RuntimeError("backup unavailable")

        async def third_provider():
            return "third provider response"

        answer, provider = await first_valid_response(
            fail_primary, fail_backup, third_provider, delay_seconds=7
        )
        self.assertEqual(answer, "third provider response")
        self.assertEqual(provider, "backup_2")

    async def test_losing_provider_is_cancelled_and_awaited(self):
        cancelled = asyncio.Event()

        async def slow_primary():
            try:
                await asyncio.sleep(1)
                return "Gemini"
            finally:
                cancelled.set()

        async def fast_backup():
            return "Groq"

        answer, provider = await first_valid_response(
            slow_primary, fast_backup, delay_seconds=0
        )
        self.assertEqual((answer, provider), ("Groq", "backup"))
        await asyncio.wait_for(cancelled.wait(), timeout=0.2)

    async def test_simultaneous_loser_exception_is_retrieved(self):
        loop = asyncio.get_running_loop()
        unhandled = []
        previous_handler = loop.get_exception_handler()
        loop.set_exception_handler(lambda _loop, context: unhandled.append(context))
        try:
            async def fail_primary():
                raise RuntimeError("primary unavailable")

            async def winning_backup():
                return "winner"

            async def losing_backup():
                await asyncio.sleep(0)
                raise RuntimeError("losing backup unavailable")

            answer, provider = await first_valid_response(
                fail_primary, winning_backup, losing_backup, delay_seconds=7
            )
            await asyncio.sleep(0)
            self.assertEqual((answer, provider), ("winner", "backup"))
            self.assertEqual(unhandled, [])
        finally:
            loop.set_exception_handler(previous_handler)

    async def test_slow_primary_can_win_if_backup_fails(self):
        async def primary():
            await asyncio.sleep(0.04)
            return "Gemini"

        async def backup():
            await asyncio.sleep(0.01)
            raise RuntimeError("Groq unavailable")

        answer, provider = await first_valid_response(primary, backup, 0.005)

        self.assertEqual((answer, provider), ("Gemini", "primary"))

    async def test_both_provider_failures_raise_error(self):
        async def primary():
            raise RuntimeError("Gemini unavailable")

        async def backup():
            raise RuntimeError("Groq unavailable")

        with self.assertRaises(RuntimeError):
            await first_valid_response(primary, backup, 0.01)


if __name__ == "__main__":
    unittest.main()
