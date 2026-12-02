import config


class BudgetExceeded(Exception):
    pass


def estimate_tokens(messages, max_tokens, tools=None):
    """Pessimistic: 1 token per 3 characters of everything sent, plus the full reply cap."""
    chars = sum(len(str(m.get("content") or "")) + len(str(m.get("tool_calls") or "")) for m in messages)
    return (chars + len(str(tools or ""))) // 3 + max_tokens


def cost_usd(tokens_in, tokens_out):
    return tokens_in * config.PRICE_IN_PER_M / 1e6 + tokens_out * config.PRICE_OUT_PER_M / 1e6


class Budget:
    def __init__(self, ceiling=None):
        self.ceiling = ceiling or config.TOKEN_BUDGET
        self.spent = self.reserved = 0
        self.tokens_in = self.tokens_out = self.calls = 0

    def reserve(self, estimate, who="agent"):
        left = self.ceiling - self.spent - self.reserved
        if estimate > left:
            raise BudgetExceeded(f"{who}: next call needs up to {estimate} tokens, only {left} of {self.ceiling} left")
        self.reserved += estimate

    def charge(self, estimate, usage):
        tin = getattr(usage, "prompt_tokens", 0) or 0
        tout = getattr(usage, "completion_tokens", 0) or 0
        self.reserved -= estimate
        self.spent += tin + tout
        self.tokens_in += tin
        self.tokens_out += tout
        self.calls += 1
        return tin, tout

    def release(self, estimate):
        self.reserved -= estimate

    def add_embedding(self, tokens):
        self.spent += tokens
        self.tokens_in += tokens
