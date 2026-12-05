"""Default partner assignment for backfill and new checkout.

Machine 1 (SHA-A) backfills existing orders as "internal".
Machine 2 (SHA-B) changes the leftover / new-checkout default to "web".

Experiment B temporarily restores the internal rule so the first queued
deploy can finish a consistent backfill.
"""

DEFAULT_PARTNER_ID = "internal"
