import json
import pytest
from fastapi.testclient import TestClient

from api import app
from gift_nodes import GiftState

@pytest.fixture(scope="module")
def client():
    return TestClient(app)

def read_sse_events(response):
    """
    Helper to parse SSE lines from TestClient and yield JSON events.
    """
    buffer = ""
    for raw_line in response.iter_lines():
        try:
            line = raw_line.decode("utf-8")
        except:
            line = raw_line
        if line == "":
            if buffer.startswith("data: "):
                yield json.loads(buffer[len("data: "):])
            buffer = ""
        else:
            buffer += line + "\n"


@pytest.mark.integration
def test_full_gift_flow(client):
    # 1) Turn 1: greeting
    state = GiftState()
    resp = client.post("/quiz", json={"user_message": "Hello!", "state": state.model_dump()})
    assert resp.status_code == 200
    evts = list(read_sse_events(resp))
    assert len(evts) == 1
    assert evts[0]["type"] == "ask_user"
    new_state = GiftState(**evts[0]["state"])

    # 2) Turn 2: answer Q2–Q4
    answer2 = "They love hiking, are adventurous, and like eco gifts."
    resp = client.post("/quiz", json={"user_message": answer2, "state": new_state.model_dump()})
    evts = list(read_sse_events(resp))
    # Should get a new ask_user (Q5–Q7)
    assert evts[0]["type"] == "ask_user"
    new_state = GiftState(**evts[0]["state"])

    # 3) Turn 3: answer Q5–Q7
    answer3 = "It’s for a birthday, no special culture, I'm their sister, budget is 100."
    resp = client.post("/quiz", json={"user_message": answer3, "state": new_state.model_dump()})
    evts = list(read_sse_events(resp))
    assert evts[0]["type"] == "ask_user"  # Q8–Q9 left
    new_state = GiftState(**evts[0]["state"])

    # 4) Turn 4: answer Q8–Q9
    answer4 = "I can put moderate effort and I prefer moderate risk."
    resp = client.post("/quiz", json={"user_message": answer4, "state": new_state.model_dump()})
    evts = list(read_sse_events(resp))
    # Should get exactly two events: "scored" then "recommendations"
    types = [e["type"] for e in evts]
    assert types == ["scored", "recommendations"]
    # Verify scored payload
    assert "gift_scores" in evts[0]
    # Verify recommendations list
    assert isinstance(evts[1]["recommendations"], list)
    assert len(evts[1]["recommendations"]) == 3