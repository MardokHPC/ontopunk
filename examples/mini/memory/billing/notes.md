---
title: Refund retry policy
owner: billing-team
status: draft
anchors: src/refunds.py
---
Retry delays double per attempt and cap at 60 seconds. Confirm this against the queue configuration before certifying.
