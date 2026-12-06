# Example routine prompt: night-slot owner check (22:50)

You own the 22:50-02:50 browser slot.

1. Check for work (for example a new freelance order). If there is work, acquire the lock, stamp it,
   do the work in your own browser profile, and release by 02:45.
2. If there is no work, make sure the lock is clear and send the Coordinator ONE priority message:
   "Night slot free." Do nothing else.

Coordinator side: pick the bot with the largest backlog, tell it (priority) the slot is lent with a hard
release at 02:45, record the loan in the change log. The borrower keeps CPU use light, uses only its own
browser profile, and releases early if it finishes.
