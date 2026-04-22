"""Rate limiting for external providers."""
import time
from collections import defaultdict
from app.core.logging import get_logger

logger = get_logger(__name__)


class RateLimiter:
    """Token bucket rate limiter for API calls."""

    def __init__(self, requests_per_minute: int = 60):
        self.rpm = requests_per_minute
        self.tokens = defaultdict(int)
        self.last_refill = defaultdict(float)

    def acquire(self, key: str = "default") -> bool:
        """Try to acquire a token for the given key."""
        now = time.time()

        # Refill tokens based on time passed
        elapsed = now - self.last_refill[key]
        refill_amount = elapsed * (self.rpm / 60.0)

        self.tokens[key] = min(self.rpm, self.tokens[key] + refill_amount)
        self.last_refill[key] = now

        if self.tokens[key] >= 1:
            self.tokens[key] -= 1
            return True

        return False

    async def wait_for_token(self, key: str = "default", timeout: float = 60):
        """Wait until a token is available."""
        start = time.time()
        while time.time() - start < timeout:
            if self.acquire(key):
                return True
            await self._sleep(0.1)

        return False

    async def _sleep(self, seconds: float):
        import asyncio
        await asyncio.sleep(seconds)


class ProviderRateLimits:
    """Rate limits for different providers."""

    def __init__(self):
        self.openai = RateLimiter(requests_per_minute=500)
        self.pexels = RateLimiter(requests_per_minute=100)
        self.tts = RateLimiter(requests_per_minute=60)

    async def check_openai(self) -> bool:
        return self.openai.acquire("openai")

    async def check_pexels(self) -> bool:
        return self.pexels.acquire("pexels")

    async def check_tts(self) -> bool:
        return self.tts.acquire("tts")


# Global rate limiter
_provider_limits = ProviderRateLimits()


def get_provider_rate_limits() -> ProviderRateLimits:
    return _provider_limits