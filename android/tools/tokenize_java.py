import re, pathlib
root = pathlib.Path(r"C:\Users\wbhh\Documents\deepseek-harness\default-workspace\tarot-counselor\android\src\com\olivia\tarot")
mapping = {
    "0xFF0A0910": "C(R.color.bg)",
    "0xFF08070D": "C(R.color.bg_deep)",
    "0xFF100E19": "C(R.color.panel)",
    "0xFF15121F": "C(R.color.panel_2)",
    "0xFF1C1826": "C(R.color.panel_4)",
    "0xFF241F33": "C(R.color.panel_3)",
    "0xFF14111F": "C(R.color.panel_2)",
    "0xFF0B0A11": "C(R.color.bg_deep)",
    "0xFF2A2438": "C(R.color.line_solid)",
    "0xFF3A3350": "C(R.color.line_solid)",
    "0xFF3A2224": "C(R.color.danger)",
    "0xFF1A1214": "C(R.color.danger_soft)",
    "0xFFC9A86A": "C(R.color.gold)",
    "0xFFBF9C5F": "C(R.color.gold)",
    "0xFFE0C58F": "C(R.color.gold_bright)",
    "0xFFECE8DF": "C(R.color.text)",
    "0xFFF2EDE2": "C(R.color.text_bright)",
    "0xFFD6D1C8": "C(R.color.text_2)",
    "0xFF918B9F": "C(R.color.muted)",
    "0xFF6E6880": "C(R.color.muted_2)",
    "0xFF221B0E": "C(R.color.on_gold)",
    "0xFF5C5670": "C(R.color.muted_2)",
}
helper = "\n    private int C(int res) { return getResources().getColor(res, getTheme()); }\n"
for p in root.glob("*.java"):
    if p.name in ("Utils.java", "HomeActivity.java", "DrawActivity.java"):
        continue
    s = p.read_text(encoding="utf-8")
    orig = s
    for k, v in mapping.items():
        s = s.replace(k, v)
    if s != orig and "private int C(int res)" not in s:
        idx = s.rfind("}")
        s = s[:idx] + helper + s[idx:]
    if s != orig:
        p.write_text(s, encoding="utf-8")
        print(p.name, "updated")
