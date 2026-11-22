from atlashub_intelligence.modules.agent.domain.policies import PromptDifficultyEvaluator


def test_prompt_difficulty_evaluator_handles_greetings_and_complexity() -> None:
    evaluator = PromptDifficultyEvaluator()

    greeting = evaluator.evaluate("Hello!", intent="ATLAS_HELP", has_tools=True)
    assert greeting.tier == "low"
    assert greeting.trivial_greeting
    assert not greeting.attach_tools

    deep = evaluator.evaluate(
        "Compare multi-outlet gross margin and explain why profit dropped while diagnosing "
        "credit facility repayment impact and financing readiness across branches?",
        intent="PROFIT_EXPLANATION",
        has_tools=True,
        max_allowed_tier="high",
    )
    assert deep.tier == "high"
    assert deep.attach_tools
    assert deep.score >= 65

    capped = evaluator.evaluate(
        "Explain why profit dropped and diagnose working capital credit readiness",
        intent="PROFIT_EXPLANATION",
        has_tools=True,
        max_allowed_tier="low",
    )
    assert capped.tier == "low"
