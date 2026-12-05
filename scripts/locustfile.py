"""Locust load test against a running VoiceGuard server.

Start the app, then:
  locust -f scripts/locustfile.py --host http://127.0.0.1:5000 --headless -u 20 -r 5 -t 30s
"""

from __future__ import annotations

import itertools
import random

from locust import HttpUser, between, task

counter = itertools.count()


class VoiceGuardUser(HttpUser):
    wait_time = between(0.01, 0.05)

    @task(3)
    def audit(self):
        i = next(counter)
        transcript = (
            "USER: I need account help.\n"
            f"AGENT: I can help with that reference {i}. Never share your password on this call."
        )
        if i % 11 == 0:
            transcript = "USER: My SSN is 999-00-1234.\nAGENT: Please do not share your social security number on this call."
        self.client.post(
            "/api/audit",
            json={"conversation_id": f"load_{i}_{random.randint(1, 10_000_000)}", "transcript": transcript},
            name="/api/audit",
        )

    @task(2)
    def stats(self):
        self.client.get("/api/stats", name="/api/stats")

    @task(2)
    def list_conversations(self):
        self.client.get("/api/conversations?page=1&page_size=25", name="/api/conversations")

    @task(1)
    def dashboard(self):
        self.client.get("/", name="/")
