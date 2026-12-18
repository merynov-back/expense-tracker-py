import time
from collections.abc import Callable
from uuid import UUID

from expense_auth.errors import InactivePrincipal, UnknownPrincipal
from expense_auth.principal import Principal, PrincipalStore

DEFAULT_MAX_ENTRIES = 10_000


class Authenticator:
    """Looks principals up in the store and keeps found ones for ttl seconds.

    ttl <= 0 disables the cache. Unknown ids are not cached. invalidate() drops a
    cached principal, e.g. after deactivation, and bumps the id's generation: a
    lookup that was in flight during invalidate() does not cache its stale result.
    At most max_entries are kept: expired ones are dropped first, then the oldest.
    The cache is per process.
    """

    def __init__(
        self,
        store: PrincipalStore,
        ttl: float,
        clock: Callable[[], float] = time.monotonic,
        max_entries: int = DEFAULT_MAX_ENTRIES,
    ) -> None:
        if max_entries < 1:
            raise ValueError("max_entries must be at least 1")
        self._store = store
        self._ttl = ttl
        self._clock = clock
        self._max_entries = max_entries
        self._cache: dict[UUID, tuple[Principal, float]] = {}
        self._generations: dict[UUID, int] = {}

    async def authenticate(self, principal_id: UUID) -> Principal:
        now = self._clock()
        cached = self._cache.get(principal_id)
        if cached is not None and cached[1] > now:
            principal = cached[0]
        else:
            generation = self._generations.get(principal_id, 0)
            found = await self._store.get(principal_id)
            if found is None:
                self._cache.pop(principal_id, None)
                raise UnknownPrincipal(principal_id)
            principal = found
            if self._ttl > 0 and self._generations.get(principal_id, 0) == generation:
                self._put(principal_id, principal, now)
        if not principal.is_active:
            raise InactivePrincipal(principal_id)
        return principal

    def invalidate(self, principal_id: UUID) -> None:
        self._generations[principal_id] = self._generations.get(principal_id, 0) + 1
        self._cache.pop(principal_id, None)

    def _put(self, principal_id: UUID, principal: Principal, now: float) -> None:
        # Re-insert so dict order stays insertion order, i.e. oldest first.
        self._cache.pop(principal_id, None)
        if len(self._cache) >= self._max_entries:
            expired = [key for key, (_, until) in self._cache.items() if until <= now]
            for key in expired:
                del self._cache[key]
        while len(self._cache) >= self._max_entries:
            del self._cache[next(iter(self._cache))]
        self._cache[principal_id] = (principal, now + self._ttl)
