from agents import RetryDecision, RetryPolicyContext


def decide_model_retry(_context: RetryPolicyContext) -> RetryDecision:
    return RetryDecision(retry=True)
