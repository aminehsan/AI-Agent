from agents import RetryDecision, RetryPolicyContext


def retry_policy(_context: RetryPolicyContext) -> RetryDecision:
    return RetryDecision(retry=True)
