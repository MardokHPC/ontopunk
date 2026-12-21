# Refund retry policy

Refund retries use exponential backoff with no maximum delay: the delay
keeps doubling for as long as the refund keeps failing.
