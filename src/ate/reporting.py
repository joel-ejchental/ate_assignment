"""Write a one-page Markdown summary of a test run."""

from pathlib import Path


def write_summary(path, run_id, results, device_info=None):
    """Write a Markdown summary at `path`.

    `results` is a list of dicts with keys 'test_id', 'outcome' (passed /
    failed / skipped), and 'message'.
    """
    passed = sum(1 for result in results if result["outcome"] == "passed")
    failed = sum(1 for result in results if result["outcome"] == "failed")
    skipped = sum(1 for result in results if result["outcome"] == "skipped")
    total = passed + failed + skipped

    lines = [f"# Camera ATE Suite — Run {run_id}", ""]
    if device_info:
        lines.append(f"**Device:** {device_info}")
    lines.append(
        f"**Result:** {passed} passed, {failed} failed, {skipped} skipped "
        f"(out of {total})"
    )
    lines.append("")

    fails = [result for result in results if result["outcome"] == "failed"]
    if fails:
        lines.append("## Failures")
        for result in fails:
            msg = result.get("message", "") or ""
            lines.append(f"- **{result['test_id']}** — {msg}".rstrip(" —"))
        lines.append("")

    skips = [result for result in results if result["outcome"] == "skipped"]
    if skips:
        lines.append("## Skipped")
        for result in skips:
            msg = result.get("message", "") or ""
            lines.append(f"- **{result['test_id']}** — {msg}".rstrip(" —"))
        lines.append("")

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(lines))
