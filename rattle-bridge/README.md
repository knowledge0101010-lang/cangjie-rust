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
| 상속 | 부모의 필드와 메서드를 자식에 복사. `super.f()`는 부모 것의 복사본을 호출 |
| 부모 클래스 타입의 값, 추상 클래스 | 실제 클래스 중 하나를 담는 `enum CjAny..`. 호출을 실제 클래스로 전달하고 객체는 그대로 공유 |
| `is`, `as`, `case d: Dog` | 그 `enum`의 `match`. 인터페이스 값에는 `downcast_ref` |
| `extend`, `prop`, `operator func` | 트레이트, `get_`/`set_` 메서드, `op_` 메서드 |
| `\|>`, `~>`, `??`, `?.`, `?T` 자동 `Some` | 호출, 클로저 합성, `match`, `Some(..)` |
| 클로저가 잡은 `var` | `Rc<RefCell<T>>` |
| `Array` (조각이 원소를 공유), `HashMap` (삽입 순서) | `cj.rt`의 `CjArray`, `CjMap` |
| 한글 등 ASCII 밖의 이름 | `이름` → `_uc774_ub984` (Rattle의 이름은 ASCII만 허용) |
| `throw`, 정수 넘침, 범위 밖 색인 | 예외를 잡는 프로그램에서는 `Err(cj::Thrown)`, 그 밖에는 패닉 |
| `try`/`catch`/`finally` | 이름표 붙은 블록. `finally`는 `return`, `break`, `continue`로 나갈 때도 실행 |
| `spawn`, `Future` | `std::thread::spawn`. 스레드의 예외는 `get()`에서 다시 던져짐 |
| `synchronized(m)` | `lock()` 뒤에 `finally`로 `unlock()` |
| `Mutex`, `Monitor`, `Condition`, `Atomic..`, `ThreadLocal` | `threads.rt`의 타입. `Mutex`는 같은 스레드가 다시 잠글 수 있음 |
| `try (r = ..)` | 나갈 때 `isClosed()`가 거짓이면 `close()` |

Rattle에서 패닉은 프로그램을 끝내고 `catch_unwind`는 `Err`를 내지 않습니다. 그래서 예외를 잡는 프로그램에서는 모든 함수, 람다, 생성자가 `Result`를 돌려줍니다. 예외를 잡지 않는 프로그램의 번역은 더 짧은 패닉 방식을 그대로 씁니다.

스레드를 쓰는 프로그램에서는 모든 공유 객체가 `Rc<RefCell<..>>` 대신 `Arc`와 잠금을 씁니다. 예외는 그 스레드만 끝내야 하므로 이때도 항상 `Result`를 씁니다. 스레드를 쓰지 않는 프로그램의 번역은 바뀌지 않습니다. 창제에서와 같이 `count++`처럼 읽고 쓰는 동작은 잠금 없이는 나뉠 수 있습니다.

## 아직 거부하는 것

- `spawn(문맥)`, `ReadWriteLock`, `Semaphore`, `Barrier`, `Timer`, `AtomicReference`의 `compareAndSwap`, 스레드 이름, 처리되지 않은 예외의 처리기 등록
- 효과 처리기(`perform`, `handle`, `resume`)
- `init` 안의 `try`에서 필드에 첫 값 넣기, 예외의 `message`를 가리는 필드, 스택 추적, `Error` 계열
- 제네릭 클래스의 상속, 제네릭 추상 클래스, 제네릭 자식을 부모 타입으로 쓰기, 타입 매개변수에 따라 달라지는 타입 검사
- 인터페이스 값을 상위 인터페이스 타입으로 쓰기, `Array<자식>`을 `Array<부모>`로 쓰기, `init` 안의 `super.멤버`
- 매크로, `foreign`
- `Float16`, `VArray`, 파일·네트워크·정규식·JSON·시간·난수 라이브러리

## 공식 문서에서 확인하지 못한 세부 사항

상속 관계, `toString()`의 `이름: 메시지` 형식, `close()` 조건은 창제 1.0.0 문서를 따랐습니다. 다음은 `cjc`로 확인해야 합니다.

- 연산자가 던지는 예외: 0으로 나누기는 `ArithmeticException`, 넘침과 잘못된 시프트는 `OverflowException`으로 했습니다.
- 언어가 스스로 던지는 예외의 `message`: 대부분 빈 문자열로 했습니다.
- `getClassName()`을 재정의하지 않은 사용자 예외의 이름: 그 클래스의 이름으로 했습니다.
- 자원이 닫히는 때: 같은 `try`의 `catch`보다 먼저로 했습니다.
- 예외로 끝난 스레드: `get()`을 부르는지와 상관없이 표준 오류에 한 줄을 남깁니다. 형식은 `cjc`와 다릅니다.
- `fetchAdd`, `fetchSub`의 넘침: 값이 한 바퀴 돌게 했습니다.
- `condition()`: 잠근 스레드만 부를 수 있게 했습니다.
- `Monitor`, `ReentrantMutex`: 1.0.0 문서의 `Mutex`, `Condition`과 같은 뜻으로 옮겼습니다.
- 부모 타입으로 부른 메서드: 실제 객체의 것을 실행합니다. `super.f()`는 그 메서드를 선언한 클래스의 부모 것을 실행합니다.
- `open`이나 `override`가 아닌 메서드의 재정의: 거부합니다. 재정의한 메서드가 더 구체적인 타입을 돌려주는 것은 받아들입니다.
- `ConcurrentModificationException`의 상위 클래스: `Exception`으로 했습니다.

## 시험

```bash
python3 tests/run.py
python3 tests/run.py /path/to/rattle
```

`run.py`는 모든 프로그램을 예외를 잡는 방식과 스레드를 쓰는 방식으로도 번역해서, 결과가 같은지 봅니다. 두 번째 명령은 Rattle 저장소의 레퍼런스 파서도 돌립니다. 먼저 그 저장소의 `antt`에서 `cargo build --release`가 필요합니다.

| 검사 | 보이는 것 | 보이지 않는 것 |
|---|---|---|
| `rustc`로 빌드하고 출력 비교 | 번역된 프로그램이 기대한 대로 동작 | Rattle 컴파일러가 받아들이는지 |
| Rattle 레퍼런스 파서 (함수 본문 포함) | Rattle 문법에 맞음 | 이름·타입·차용 검사, 증명, 매크로 인자의 문법 |

**정식 `rattle` 컴파일러로는 아직 빌드하거나 증명하지 않았습니다.** 부트스트랩에 메모리 32GiB와 12코어 기준 4~6시간이 필요합니다. 공식 `cjc`와 출력을 직접 비교하지도 않았습니다. 기대 출력은 레슨의 주석에서 가져왔고, 주석이 없거나 틀린 여덟 개는 `tests/expected/`에, 새 시험은 `tests/features/`에 손으로 적었습니다.

정식 컴파일러에서 먼저 확인할 곳은 `impl Clone for Box<dyn I>`입니다. Rattle 저장소에서 같은 예를 찾지 못했습니다.

## 출처

Rattle은 Anthropic이 Apache-2.0으로 공개한 연구 미리보기이고, 창제는 Huawei의 언어입니다. 이 폴더에는 두 프로젝트의 소스를 복사해 넣지 않았습니다. 검사 스크립트가 쓰는 짧은 정의 하나만 Rattle의 `Programs.antt`를 따릅니다.
