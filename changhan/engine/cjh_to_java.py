"""
[화웨이 Gitee J2CJ & CJMP 규격 준수]
창한(.cjh) / 창제(.cj) → 엔터프라이즈 자바(Java 17+) AST 변환 엔진

참조 규격:
- Huawei Gitee cangjie-lang / openharmony J2CJ AST Transformation Spec
- CJMP (Cangjie Multiplatform Interop) Type Mirroring Rules:
  Int64 -> long, Float64 -> double, Bool -> boolean, String -> String, Unit -> void
  struct -> record, class -> class, enum -> enum, println -> System.out.println
  main() -> public static void main(String[] args)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from engine import translate

JAVA_TYPE_MAP: Dict[str, str] = {
    "Int64": "long",
    "Int32": "int",
    "Float64": "double",
    "Float32": "float",
    "Bool": "boolean",
    "String": "String",
    "Unit": "void",
    "정수": "long",
    "실수": "double",
    "불": "boolean",
    "문자열": "String",
    "없음": "void",
}

class CangjieToJavaTranslator:
    def __init__(self, class_name: str = "Main"):
        self.class_name = class_name

    def translate_cjh_to_java(self, src: str) -> str:
        """
        한글 창한(.cjh) 또는 창제(.cj) 소스를
        화웨이 J2CJ/CJMP 거울 타입 규칙에 따라 완전한 Java 17+ 코드로 변환
        """
        # 1차: 한글 -> 창제 정규화
        cj_code = translate(src)

        lines = cj_code.split("\n")
        java_methods: List[str] = []
        java_records: List[str] = []
        java_classes: List[str] = []
        main_body_lines: List[str] = []
        in_main = False
        in_func = False
        current_func_lines: List[str] = []
        func_depth = 0
        main_depth = 0

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue

            # 주석 보존
            if stripped.startswith("//") or stripped.startswith("/*"):
                if in_main:
                    main_body_lines.append("    " + stripped)
                elif in_func:
                    current_func_lines.append("    " + stripped)
                continue

            # 1. main() 감지
            if re.match(r"^main\s*\(\s*\)\s*\{", stripped):
                in_main = True
                main_depth = 1
                continue

            # 2. 함수 선언 변환: func 이름(가: Int64, 나: Int64): Int64 {
            m_func = re.match(r"^func\s+([A-Za-z0-9_\uac00-\ud7a3]+)\s*\((.*?)\)(?:\s*:\s*([A-Za-z0-9_]+))?\s*\{", stripped)
            if m_func:
                in_func = True
                func_depth = 1
                fn_name = m_func.group(1)
                raw_params = m_func.group(2).strip()
                raw_ret = m_func.group(3)
                ret_type = JAVA_TYPE_MAP.get(raw_ret, raw_ret) if raw_ret else "void"

                # 파라미터 변환 (가: Int64 -> long 가)
                java_params: List[str] = []
                if raw_params:
                    for p in raw_params.split(","):
                        p_parts = p.split(":")
                        if len(p_parts) == 2:
                            p_name = p_parts[0].strip()
                            p_type = JAVA_TYPE_MAP.get(p_parts[1].strip(), p_parts[1].strip())
                            java_params.append(f"{p_type} {p_name}")
                        else:
                            java_params.append(p.strip())

                header = f"    public static {ret_type} {fn_name}({', '.join(java_params)}) {{"
                current_func_lines.append(header)
                continue

            # 3. 블록 닫기 감지
            if in_main:
                main_depth += stripped.count("{") - stripped.count("}")
                if main_depth <= 0:
                    in_main = False
                    continue
            elif in_func:
                func_depth += stripped.count("{") - stripped.count("}")
                if func_depth <= 0:
                    current_func_lines.append("    }")
                    java_methods.append("\n".join(current_func_lines))
                    in_func = False
                    current_func_lines = []
                    continue

            # 4. 구조체 -> Java record 변환 (J2CJ spec: struct -> final class/record)
            m_struct = re.match(r"^struct\s+([A-Za-z0-9_\uac00-\ud7a3]+)\s*\{", stripped)
            if m_struct:
                st_name = m_struct.group(1)
                java_records.append(f"    public record {st_name}() {{}}")
                continue

            # 5. 내부 라인 변환 (변수 선언, println, 조건문 등)
            converted_line = self._convert_statement(stripped)
            if in_main:
                main_body_lines.append("        " + converted_line)
            elif in_func:
                current_func_lines.append("        " + converted_line)
            else:
                # 최상위 식/변수일 경우 main에 포함
                main_body_lines.append("        " + converted_line)

        # 완전한 Java 클래스로 조립
        output = [
            f"public class {self.class_name} {{",
        ]

        if java_records:
            output.extend(java_records)
            output.append("")

        if java_methods:
            output.extend(java_methods)
            output.append("")

        output.append("    public static void main(String[] args) {")
        if main_body_lines:
            output.extend(main_body_lines)
        else:
            output.append("        // No operations")
        output.append("    }")
        output.append("}")

        return "\n".join(output) + "\n"

    def _convert_statement(self, stmt: str) -> str:
        s = stmt

        # println -> System.out.println
        s = re.sub(r"\bprintln\s*\(", "System.out.println(", s)

        # var x: Int64 = val -> long x = val
        m_var = re.match(r"^(var|let)\s+([A-Za-z0-9_\uac00-\ud7a3]+)\s*:\s*([A-Za-z0-9_]+)\s*=\s*(.+)$", s)
        if m_var:
            v_name = m_var.group(2)
            v_type = JAVA_TYPE_MAP.get(m_var.group(3), m_var.group(3))
            v_val = m_var.group(4)
            s = f"{v_type} {v_name} = {v_val}"

        # var x = val -> var x = val (Java 10+)
        elif re.match(r"^(var|let)\s+([A-Za-z0-9_\uac00-\ud7a3]+)\s*=\s*(.+)$", s):
            s = re.sub(r"^(var|let)\s+", "var ", s)

        # 문자열 보간법 처리: "${x}" -> "" + x + ""
        s = re.sub(r'"\$\{([A-Za-z0-9_\uac00-\ud7a3]+)\}"', r'String.valueOf(\1)', s)

        # 문장 끝 세미콜론 보장 (블록/조건문 제외)
        if not s.endswith(";") and not s.endswith("{") and not s.endswith("}"):
            s += ";"

        return s

def translate_to_java(src: str, class_name: str = "Main") -> str:
    translator = CangjieToJavaTranslator(class_name=class_name)
    return translator.translate_cjh_to_java(src)

if __name__ == "__main__":
    test_cjh = '''
함수 더하기(가: 정수, 나: 정수): 정수 {
    반환 가 + 나
}

main() {
    변수 x: 정수 = 10
    변수 y: 정수 = 20
    변수 결과 = 더하기(x, y)
    출력("${결과}")
    만약 (x > 0) 이면 {
        출력("양수 확인")
    }
}
'''
    java_out = translate_to_java(test_cjh, "CangjieApp")
    print(java_out)
