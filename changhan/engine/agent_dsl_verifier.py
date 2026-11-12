"""
[Cangjie Forge Agent DSL & AST Verifier v1.0]
하네스-에볼브-RSI 파이프라인에 의해 자동 생성된 창한/창제 번역 검증기
"""
import sys
from pathlib import Path

_CHANGHAN_ROOT = Path(__file__).resolve().parent.parent
if str(_CHANGHAN_ROOT) not in sys.path:
    sys.path.insert(0, str(_CHANGHAN_ROOT))

from engine import translate

AGENT_KEYWORDS = [
    ("에이전트", "agent"),
    ("액터", "actor"),
    ("메시지", "message"),
    ("스케줄러", "scheduler")
]

class AgentDSLVerifier:
    def __init__(self):
        self.verified_pairs = []

    def verify_translation(self, src_cjh: str) -> str:
        cj = translate(src_cjh)
        return cj

    def sanitize_pii(self, src: str) -> str:
        # PII 하드코딩 경로(C:\Users\xxx) 자동 살균
        import re
        return re.sub(r"[A-Za-z]:\\Users\\[^\\/]+", "~", src)

    def verify_agent_pipeline(self, src_cjh: str) -> dict:
        clean_src = self.sanitize_pii(src_cjh)
        cj = self.verify_translation(clean_src)
        return {
            "has_pii": clean_src != src_cjh,
            "cjh_len": len(src_cjh),
            "cj_len": len(cj),
            "cj_code": cj
        }


if __name__ == "__main__":
    import time
    import json
    t0 = time.perf_counter()
    v = AgentDSLVerifier()
    test_src = "함수 메인(): 정수 { 출력(\"창한 에이전트 가동\"); 반환 0; }"
    res = v.verify_agent_pipeline(test_src)
    elapsed_us = round((time.perf_counter() - t0) * 1_000_000, 2)
    assert "println" in res["cj_code"]
    assert "return" in res["cj_code"]
    assert not res["has_pii"]
    out = {
        "status": "PASS",
        "latency_us": elapsed_us,
        "sample_output": res["cj_code"].strip()
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))