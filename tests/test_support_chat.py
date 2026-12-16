from datetime import date

from src.support_chat import SupportRequest, decide


def test_past_deadline_requires_educator_follow_up():
    request = SupportRequest("learner-7", "biology-201", "Is the quiz still open?", date(2026, 10, 20), date(2026, 10, 28))

    result = decide(request)

    assert result.needs_educator_follow_up is True
    assert result.reason == "deadline passed; educator review requested"
