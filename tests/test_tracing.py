from tests.conftest import FakeLLM
from underwriting.tracing import Tracer


# ---------- trace file ----------
def test_tracer_writes_one_line_per_run(tmp_path):
    tracer = Tracer(tmp_path)

    tracer.run(
        case_id="APP-001",
        step=1,
        agent="intake",
        attempt=1,
        inputs={"x": 1},
        llm=FakeLLM(["hi"]),
        call=lambda llm: {"text": llm.complete("s", "u").text},
    )

    assert len((tmp_path / "APP-001.jsonl").read_text().splitlines()) == 1
