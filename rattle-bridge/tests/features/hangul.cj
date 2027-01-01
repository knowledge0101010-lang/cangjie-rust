// Names and text outside ASCII. A string is measured in bytes.
func 인사(이름: String): String { "안녕, ${이름}!" }

main() {
    println(인사("창제"))
    println("仓颉".size)
    println("한글".toRuneArray())
}
// Output:
// 안녕, 창제!
// 6
// [한, 글]
