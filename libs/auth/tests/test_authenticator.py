import asyncio
from uuid import UUID, uuid4

import pytest
from expense_auth import (
    Authenticator,
    InactivePrincipal,
    Principal,
    PrincipalStore,
    UnknownPrincipal,
)

TTL = 5.0


class FakeStore:
    def __init__(self, *principals: Principal) -> None:
        self.principals = {principal.id: principal for principal in principals}
        self.calls: list[UUID] = []

    async def get(self, principal_id: UUID) -> Principal | None:
        self.calls.append(principal_id)
        return self.principals.get(principal_id)


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def principal(is_active: bool = True) -> Principal:
    return Principal(id=uuid4(), role="member", is_active=is_active)


def make(
    *principals: Principal, max_entries: int = 100
) -> tuple[Authenticator, FakeStore, FakeClock]:
    store = FakeStore(*principals)
    clock = FakeClock()
    return Authenticator(store, TTL, clock, max_entries), store, clock


class BlockingStore(FakeStore):
    """get() waits until released, so the test can act while a lookup is in flight."""

    def __init__(self, *principals: Principal) -> None:
        super().__init__(*principals)
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def get(self, principal_id: UUID) -> Principal | None:
        result = await super().get(principal_id)
        self.started.set()
        await self.release.wait()
        return result


def test_fake_store_matches_protocol() -> None:
    store: PrincipalStore = FakeStore()
    assert store is not None


def test_returns_active_principal() -> None:
    user = principal()
    auth, store, _ = make(user)
    assert asyncio.run(auth.authenticate(user.id)) == user
    assert store.calls == [user.id]


def test_cached_within_ttl() -> None:
    user = principal()
    auth, store, clock = make(user)
    asyncio.run(auth.authenticate(user.id))
    clock.now += TTL - 0.001
    assert asyncio.run(auth.authenticate(user.id)) == user
    assert store.calls == [user.id]


def test_reloaded_after_ttl() -> None:
    user = principal()
    auth, store, clock = make(user)
    asyncio.run(auth.authenticate(user.id))
    clock.now += TTL
    asyncio.run(auth.authenticate(user.id))
    assert store.calls == [user.id, user.id]


def test_reload_after_ttl_sees_deactivation() -> None:
    user = principal()
    auth, store, clock = make(user)
    asyncio.run(auth.authenticate(user.id))
    store.principals[user.id] = Principal(user.id, user.role, is_active=False)
    clock.now += TTL
    with pytest.raises(InactivePrincipal):
        asyncio.run(auth.authenticate(user.id))


def test_unknown_principal() -> None:
    auth, _, _ = make()
    missing = uuid4()
    with pytest.raises(UnknownPrincipal) as error:
        asyncio.run(auth.authenticate(missing))
    assert error.value.principal_id == missing
    assert str(error.value) == str(missing)


def test_unknown_is_not_cached() -> None:
    auth, store, _ = make()
    missing = uuid4()
    for _ in range(2):
        with pytest.raises(UnknownPrincipal):
            asyncio.run(auth.authenticate(missing))
    assert store.calls == [missing, missing]


def test_expired_entry_dropped_when_principal_is_gone() -> None:
    user = principal()
    auth, store, clock = make(user)
    asyncio.run(auth.authenticate(user.id))
    del store.principals[user.id]
    clock.now += TTL
    with pytest.raises(UnknownPrincipal):
        asyncio.run(auth.authenticate(user.id))
    store.principals[user.id] = user
    asyncio.run(auth.authenticate(user.id))
    assert store.calls == [user.id, user.id, user.id]


def test_inactive_principal() -> None:
    user = principal(is_active=False)
    auth, _, _ = make(user)
    with pytest.raises(InactivePrincipal) as error:
        asyncio.run(auth.authenticate(user.id))
    assert error.value.principal_id == user.id


def test_inactive_from_cache() -> None:
    user = principal(is_active=False)
    auth, store, _ = make(user)
    for _ in range(2):
        with pytest.raises(InactivePrincipal):
            asyncio.run(auth.authenticate(user.id))
    assert store.calls == [user.id]


def test_invalidate_forces_reload() -> None:
    user = principal()
    auth, store, _ = make(user)
    asyncio.run(auth.authenticate(user.id))
    store.principals[user.id] = Principal(user.id, user.role, is_active=False)
    auth.invalidate(user.id)
    with pytest.raises(InactivePrincipal):
        asyncio.run(auth.authenticate(user.id))
    assert store.calls == [user.id, user.id]


def test_invalidate_unknown_is_noop() -> None:
    auth, _, _ = make()
    auth.invalidate(uuid4())


def test_default_clock_is_monotonic() -> None:
    user = principal()
    auth = Authenticator(FakeStore(user), TTL)
    assert asyncio.run(auth.authenticate(user.id)) == user


def test_invalidate_during_lookup_does_not_cache_stale_principal() -> None:
    user = principal()

    async def scenario() -> None:
        store = BlockingStore(user)
        auth = Authenticator(store, TTL, FakeClock())
        lookup = asyncio.create_task(auth.authenticate(user.id))
        await store.started.wait()
        # deactivate + invalidate while the lookup still holds the active principal
        store.principals[user.id] = Principal(user.id, user.role, is_active=False)
        auth.invalidate(user.id)
        store.release.set()
        assert await lookup == user
        with pytest.raises(InactivePrincipal):
            await auth.authenticate(user.id)
        assert store.calls == [user.id, user.id]

    asyncio.run(scenario())


def test_lookup_after_invalidate_is_cached_again() -> None:
    user = principal()
    auth, store, _ = make(user)
    auth.invalidate(user.id)
    asyncio.run(auth.authenticate(user.id))
    asyncio.run(auth.authenticate(user.id))
    assert store.calls == [user.id]


def test_zero_ttl_disables_cache() -> None:
    user = principal()
    store = FakeStore(user)
    auth = Authenticator(store, 0, FakeClock())
    asyncio.run(auth.authenticate(user.id))
    asyncio.run(auth.authenticate(user.id))
    assert store.calls == [user.id, user.id]


def test_max_entries_must_be_positive() -> None:
    with pytest.raises(ValueError, match="max_entries"):
        Authenticator(FakeStore(), TTL, max_entries=0)


def test_overflow_drops_expired_entries_first() -> None:
    old, fresh, new = principal(), principal(), principal()
    auth, store, clock = make(old, fresh, new, max_entries=2)
    asyncio.run(auth.authenticate(old.id))
    clock.now += TTL - 1
    asyncio.run(auth.authenticate(fresh.id))
    clock.now += 1  # old expired, fresh not
    asyncio.run(auth.authenticate(new.id))
    store.calls.clear()
    asyncio.run(auth.authenticate(fresh.id))
    asyncio.run(auth.authenticate(new.id))
    assert store.calls == []


def test_overflow_drops_oldest_when_nothing_expired() -> None:
    first, second, third = principal(), principal(), principal()
    auth, store, _ = make(first, second, third, max_entries=2)
    for user in (first, second, third):
        asyncio.run(auth.authenticate(user.id))
    store.calls.clear()
    asyncio.run(auth.authenticate(second.id))
    asyncio.run(auth.authenticate(third.id))
    assert store.calls == []
    asyncio.run(auth.authenticate(first.id))
    assert store.calls == [first.id]


def test_refreshed_entry_becomes_newest() -> None:
    first, second, third = principal(), principal(), principal()
    auth, store, clock = make(first, second, third, max_entries=2)
    asyncio.run(auth.authenticate(first.id))
    asyncio.run(auth.authenticate(second.id))
    clock.now += TTL  # both expired; reloading first moves it to the end
    asyncio.run(auth.authenticate(first.id))
    asyncio.run(auth.authenticate(third.id))  # drops expired second
    store.calls.clear()
    asyncio.run(auth.authenticate(first.id))
    asyncio.run(auth.authenticate(third.id))
    assert store.calls == []
