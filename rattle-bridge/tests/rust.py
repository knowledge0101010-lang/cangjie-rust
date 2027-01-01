"""Builds a translated program with rustc, which the Rust dialect of Rattle follows."""
import pathlib
import subprocess


def compile_with_rustc(folder):
    """Copies src/*.rt to rust/*.rs without the dialect line, and compiles them. Gives the program."""
    folder = pathlib.Path(folder)
    out = folder / "rust"
    out.mkdir(exist_ok=True)
    for f in (folder / "src").glob("*.rt"):
        (out / f"{f.stem}.rs").write_text(
            f.read_text(encoding="utf-8").replace("#![dialect(Rust)]\n", ""), encoding="utf-8")
    done = subprocess.run(["rustc", "--edition", "2021", "-Cpanic=abort", "-Coverflow-checks=on", "-Cdebuginfo=0", "--cap-lints=allow",
                           "-o", out / "program", out / "main.rs"], capture_output=True, encoding="utf-8")
    if done.returncode:
        raise RuntimeError(done.stderr)
    return out / "program"
