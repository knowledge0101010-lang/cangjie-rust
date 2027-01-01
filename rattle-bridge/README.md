# rattle-bridge: Cangjie → Rattle

`cj2rt`는 창제(Cangjie, 仓颉) 프로그램을 [Rattle](https://github.com/anthropics/rattle)의 Rust 방언(`#![dialect(Rust)]`) 소스로 옮기는 프런트엔드입니다. 여러 언어를 Rattle로 모으는 작업의 첫 번째 언어입니다.

```bash
cd rattle-bridge
python3 -m cj2rt ../lessons/intermediate/03-Enums/script.cj -o out/enums
```

`out/enums/src/`에 번역된 `main.rt`와 실행 시간 지원 코드 `cj.rt`가 생깁니다.

## 원칙

지원하지 않는 구문은 추측해서 옮기지 않습니다. `파일:줄: error: 이유`를 내고 멈춥니다.

## 창제의 의미를 옮기는 방법

| 창제 | Rattle |
|---|---|
| `class` (참조 공유) | `Rc<RefCell<..>>`를 감싼 핸들 |
| `struct` (값 복사) | 복사 지점마다 `clone` |
| `interface` 값 | `Box<dyn I>` |
| `enum`, `match`, `where` 가드 | `enum`, 이름표 붙은 블록과 `if let` |
| 상속 | 부모의 필드와 메서드를 자식에 복사 |
| `extend`, `prop`, `operator func` | 트레이트, `get_`/`set_` 메서드, `op_` 메서드 |
| `\|>`, `~>`, `??`, `?.`, `?T` 자동 `Some` | 호출, 클로저 합성, `match`, `Some(..)` |
| 클로저가 잡은 `var` | `Rc<RefCell<T>>` |
| `Array` (조각이 원소를 공유), `HashMap` (삽입 순서) | `cj.rt`의 `CjArray`, `CjMap` |
| 한글 등 ASCII 밖의 이름 | `이름` → `_uc774_ub984` (Rattle의 이름은 ASCII만 허용) |
| 정수 넘침, 범위 밖 색인, 잡히지 않은 `throw` | 패닉 |

## 아직 거부하는 것

- `spawn`, `synchronized`: 지금의 객체 표현(`Rc`)은 스레드 사이에 넘길 수 없습니다.
- `try`/`catch`, 효과 처리기: Rattle에서 패닉은 프로그램을 끝내므로 `Result`로 바꾸는 단계가 필요합니다.
- 자식 객체를 부모 클래스 타입으로 쓰기, 실행 중 타입 검사, 추상 클래스, 매크로, `foreign`
- `Float16`, `VArray`, 파일·네트워크·정규식·JSON·시간·난수 라이브러리

## 시험

```bash
python3 tests/run.py
python3 tests/run.py /path/to/rattle
```

두 번째 명령은 Rattle 저장소의 레퍼런스 파서도 돌립니다. 먼저 그 저장소의 `antt`에서 `cargo build --release`가 필요합니다.

| 검사 | 보이는 것 | 보이지 않는 것 |
|---|---|---|
| `rustc`로 빌드하고 출력 비교 | 번역된 프로그램이 기대한 대로 동작 | Rattle 컴파일러가 받아들이는지 |
| Rattle 레퍼런스 파서 (함수 본문 포함) | Rattle 문법에 맞음 | 이름·타입·차용 검사, 증명, 매크로 인자의 문법 |

**정식 `rattle` 컴파일러로는 아직 빌드하거나 증명하지 않았습니다.** 부트스트랩에 메모리 32GiB와 12코어 기준 4~6시간이 필요합니다. 공식 `cjc`와 출력을 직접 비교하지도 않았습니다. 기대 출력은 레슨의 주석에서 가져왔고, 주석이 없거나 틀린 다섯 개는 `tests/expected/`에, 새 시험은 `tests/features/`에 손으로 적었습니다.

정식 컴파일러에서 먼저 확인할 곳은 `impl Clone for Box<dyn I>`입니다. Rattle 저장소에서 같은 예를 찾지 못했습니다.

## 출처

Rattle은 Anthropic이 Apache-2.0으로 공개한 연구 미리보기이고, 창제는 Huawei의 언어입니다. 이 폴더에는 두 프로젝트의 소스를 복사해 넣지 않았습니다. 검사 스크립트가 쓰는 짧은 정의 하나만 Rattle의 `Programs.antt`를 따릅니다.
