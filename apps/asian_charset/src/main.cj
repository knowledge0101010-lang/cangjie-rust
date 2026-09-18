package asian_charset

/**
 * 범아시아 문자 체계 — 순수 창제(Cangjie) 상용 재현.
 * 출처: /Volumes/Untitled/magic_build 설계 메모 → 실제 컴파일·실행 가능 코드.
 */

enum ChineseVariant {
    | Simplified
    | Traditional
    | HongKongCantonese
}

enum JapaneseStyle {
    | Shinjitai
    | Kyujitai
    | Kokuji
}

enum MinorityScript {
    | ChuNom
    | Sawndip
}

enum PhoneticScript {
    | Tibetan
    | Mongolian
    | Uyghur
}

enum CharacterRegion {
    | GreaterChina(ChineseVariant)
    | Japan(JapaneseStyle)
    | SoutheastAsiaAndMinority(MinorityScript)
    | NonHanziMinority(PhoneticScript)
}

struct AsianCharacter {
    let glyph: String
    let unicodeHex: String
    let regionInfo: CharacterRegion
    let description: String

    public init(
        glyph: String,
        unicodeHex: String,
        regionInfo: CharacterRegion,
        description: String
    ) {
        this.glyph = glyph
        this.unicodeHex = unicodeHex
        this.regionInfo = regionInfo
        this.description = description
    }
}

func analyze(region: CharacterRegion): String {
    match (region) {
        case GreaterChina(variant) => match (variant) {
            case Simplified => "중화권 · 간체자"
            case Traditional => "중화권 · 정체/번체"
            case HongKongCantonese => "중화권 · 홍콩 광둥어 고유 한자"
        }
        case Japan(style) => match (style) {
            case Shinjitai => "일본 · 신자체"
            case Kyujitai => "일본 · 구자체"
            case Kokuji => "일본 · 국자"
        }
        case SoutheastAsiaAndMinority(script) => match (script) {
            case ChuNom => "동남아 · 베트남 쯔놈"
            case Sawndip => "소수민족 · 장족 방괴장자"
        }
        case NonHanziMinority(script) => match (script) {
            case Tibetan => "비한자 · 티베트 문자"
            case Mongolian => "비한자 · 몽골 문자"
            case Uyghur => "비한자 · 위구르 아랍 문자"
        }
    }
}

func buildDatabase(): Array<AsianCharacter> {
    [
        AsianCharacter(
            "冇",
            "U+5187",
            CharacterRegion.GreaterChina(ChineseVariant.HongKongCantonese),
            "없다(have not) — 광둥어 고유 한자"
        ),
        AsianCharacter(
            "桜",
            "U+685C",
            CharacterRegion.Japan(JapaneseStyle.Shinjitai),
            "벚나무 앵 — 현대 일본 신자체"
        ),
        AsianCharacter(
            "字",
            "U+5B57",
            CharacterRegion.SoutheastAsiaAndMinority(MinorityScript.ChuNom),
            "글자 — 쯔놈 계열 참조 표기"
        ),
        AsianCharacter(
            "བོད",
            "U+0F56 U+0F7C U+0F51",
            CharacterRegion.NonHanziMinority(PhoneticScript.Tibetan),
            "티베트(Bod) — 티베트 표음문자"
        ),
        AsianCharacter(
            "龙",
            "U+9F99",
            CharacterRegion.GreaterChina(ChineseVariant.Simplified),
            "용 — 간체자"
        ),
        AsianCharacter(
            "龍",
            "U+9F8D",
            CharacterRegion.GreaterChina(ChineseVariant.Traditional),
            "용 — 정체자"
        )
    ]
}

func countByRegion(db: Array<AsianCharacter>): (Int64, Int64, Int64, Int64) {
    var china: Int64 = 0
    var japan: Int64 = 0
    var sea: Int64 = 0
    var phonetic: Int64 = 0
    for (item in db) {
        match (item.regionInfo) {
            case GreaterChina(_) => china++
            case Japan(_) => japan++
            case SoutheastAsiaAndMinority(_) => sea++
            case NonHanziMinority(_) => phonetic++
        }
    }
    (china, japan, sea, phonetic)
}

main(): Int64 {
    println("==================================================")
    println("  범아시아 다국어 문자 체계 (Cangjie)")
    println("  상용 재현 · 실재 실행 바이너리")
    println("==================================================")

    let db = buildDatabase()
    for (charData in db) {
        println("▶ ${charData.glyph} | ${charData.unicodeHex}")
        println("  ${charData.description}")
        println("  [분석] ${analyze(charData.regionInfo)}")
        println("")
    }

    let (c, j, s, p) = countByRegion(db)
    println("--- 통계 ---")
    println("중화권=${c} 일본=${j} 동남아/소수=${s} 표음=${p} 합계=${db.size}")
    println("OK")
    0
}
