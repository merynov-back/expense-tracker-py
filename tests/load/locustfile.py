"""Load scenarios from spec.md (Навантаження), run by make load.

Each locust user acts as its own seeded member, so PATCH versions never collide.
"""

import calendar
import itertools
import random
from datetime import date
from uuid import UUID

from locust import HttpUser, between, task

from scripts.seed_load import (
    CAMPAIGNS,
    CATEGORIES,
    CURRENCIES,
    EXPENSES,
    USERS,
    campaign,
    category_id,
    expense_id,
    user_id,
)

YEAR = 2026
_member_index = itertools.count()


class Member(HttpUser):
    wait_time = between(0.1, 0.3)

    def on_start(self) -> None:
        self.index = next(_member_index) % USERS
        self.rng = random.Random(self.index)
        self.client.headers["X-User-Id"] = str(user_id(self.index))
        self.own_expenses = list(range(self.index, EXPENSES, USERS))
        self.versions: dict[int, int] = {}

    @task(60)
    def summary(self) -> None:
        month = self.rng.randint(1, 12)
        last_day = calendar.monthrange(YEAR, month)[1]
        self.client.get(
            "/expenses/summary",
            params={
                "campaign": campaign(self.rng.randrange(CAMPAIGNS)),
                "from": date(YEAR, month, 1).isoformat(),
                "to": date(YEAR, month, last_day).isoformat(),
            },
            name="GET /expenses/summary",
        )

    @task(25)
    def create(self) -> None:
        body = {
            "campaign": campaign(self.rng.randrange(CAMPAIGNS)),
            "category_id": str(category_id(self.rng.randrange(CATEGORIES))),
            "amount": f"{self.rng.randint(100, 100000) / 100:.2f}",
            "currency": self.rng.choice(CURRENCIES),
            "spent_on": date(YEAR, self.rng.randint(1, 12), 1).isoformat(),
        }
        key = str(UUID(int=self.rng.getrandbits(128)))
        self.client.post(
            "/expenses",
            json=body,
            headers={"Idempotency-Key": key},
            name="POST /expenses",
        )

    @task(10)
    def update(self) -> None:
        n = self.rng.choice(self.own_expenses)
        body = {
            "version": self.versions.get(n, 1),
            "amount": f"{self.rng.randint(100, 100000) / 100:.2f}",
        }
        response = self.client.patch(
            f"/expenses/{expense_id(n)}", json=body, name="PATCH /expenses/{id}"
        )
        if response.status_code == 200:
            self.versions[n] = response.json()["version"]

    @task(5)
    def ready(self) -> None:
        self.client.get("/ready", name="GET /ready")
