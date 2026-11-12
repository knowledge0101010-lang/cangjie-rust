# DeepSeek Filebox + Operator (통합 도구)

이 디렉터리는 **저장소·자료 정리 도구**를 `cangjie-cursor` 안에 통합한 것입니다.
Cangjie 작업과 직접 결합하지는 않으며, `tools/` 아래 **독립 실행형**으로 동작합니다.

## 두 가지 도구

| 도구 | 하는 일 |
|---|---|
| **Filebox** (`tools/filebox_*.py`) | 파일 트리 전체를 **하나의 SQLite 파일**로 색인·중복제거·검증. 내용해시 기반으로 같은 파일은 1회만 저장하고, 대용량 바이너리는 지문만 남깁니다. |
| **Operator** (`tools/operator_mcp.py`) | **화면 캡처 + 마우스·키보드 주입**을 MCP로 노출. 안전 기본값(입력 비활성·dry-run·경계검사·감사로그·킬스위치). |

측정된 효과(원 저장소 기준): 209,902 항목 / 83.04 GB 대표 → **단일 402 MB 파일**,
고유 내용 12,047개(273 MB), 중복 인스턴스 142,959개 제거, 원본 재독 검증 불일치 0.
자세한 수치와 한계는 [`docs/RESULTS.md`](docs/RESULTS.md), [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md).

## 빠른 사용

```powershell
# 파일함 만들기 (원본은 그대로 둠)
python tools/filebox_build.py --phase index --sources "C:\path\to\tree=tree" --db .\box.db
python tools/filebox_build.py --phase fill  --db .\box.db
python tools/filebox_ops.py verify    --db .\box.db     # 원본 재독 sha256 대조
python tools/box_selfcheck.py         --db .\box.db     # 저장 내용 자체 무결성

# 조회
python tools/filebox_query.py stats --db .\box.db
python tools/filebox_query.py list  --db .\box.db --tag tree --limit 20

# MCP 서버 (Agent TARS / UI-TARS 마운트용, 읽기 전용)
python tools/filebox_mcp.py --db .\box.db

# 로컬 오퍼레이터 (기본 비활성·dry-run)
python tools/operator_mcp.py
python tools/operator_mcp.py --enable-input --audit .\operator-audit.jsonl
```

## 테스트

```powershell
cd tools/deepseek-filebox
python -m pytest tests -q          # 17개: 파일함 6 + MCP 3 + 오퍼레이터 8
```

오퍼레이터 테스트는 **실제 커서를 움직이지 않습니다**(비활성 경로·dry-run·경계·panic·감사로그만 검증).

## 안전 (반드시 읽기)

- 입력은 **`--enable-input` 없이는 100% 거부**됩니다.
- 원격/무인 사용 시 격리 대상 + 사람 승인 + 감사 로그를 전제로 하세요.
- Filebox는 **백업이 아닙니다**: 원본이 사라지면 대용량 바이너리는 복원할 수 없습니다
  (내용은 텍스트 파일에 한해 저장됨).

## 출처

원본 저장소: <https://github.com/knowledge0101010-lang/deepseek-filebox> (MIT).
MCP 통합 참조: [bytedance/UI-TARS-desktop](https://github.com/bytedance/UI-TARS-desktop) (Apache-2.0).
