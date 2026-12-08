# Replace literal hex colours and text sizes in Android layouts with token references.
# Run once; prints a per-file count so the result can be verified.
import re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent / "res"

COLORS = {
    "#0A0910": "@color/bg",
    "#0D0D12": "@color/bg",
    "#0C0A13": "@color/bg_deep",
    "#100E19": "@color/panel",
    "#15121F": "@color/panel_2",
    "#1A1626": "@color/panel_3",
    "#1C1826": "@color/panel_4",
    "#221B0E": "@color/on_gold",
    "#221C30": "@color/card_back_b",
    "#241F2E": "@color/card_back_a",
    "#2A2438": "@color/line_solid",
    "#918B9F": "@color/muted",
    "#C9A86A": "@color/gold",
    "#C9A84C": "@color/gold",
    "#D6D1C8": "@color/text_2",
    "#E0C58F": "@color/gold_bright",
    "#ECE8DF": "@color/text",
    "#F2EDE2": "@color/text_bright",
    "#1A1016": "@color/danger_soft",
    "#00000000": "@color/transparent",
    "#8C918B9F": "@color/muted_2",   # invalid 8-digit hex in the original
    "#666": "@color/muted",
}

SIZES = {
    "10sp": "@dimen/fs_11",
    "11sp": "@dimen/fs_11",
    "12sp": "@dimen/fs_12",
    "13sp": "@dimen/fs_13",
    "14sp": "@dimen/fs_14",
    "15sp": "@dimen/fs_15",
    "16sp": "@dimen/fs_16",
    "17sp": "@dimen/fs_17",
    "18sp": "@dimen/fs_18",
    "20sp": "@dimen/fs_20",
    "22sp": "@dimen/fs_22",
    "24sp": "@dimen/fs_26",
}

def main():
    targets = sorted(list(ROOT.glob("layout/*.xml")) + list(ROOT.glob("layout-sw600dp/*.xml")))
    total = 0
    for f in targets:
        src = f.read_text(encoding="utf-8")
        out = src
        n = 0
        # colours (case-insensitive, longest first so 8-digit wins over 6)
        for hexv in sorted(COLORS, key=len, reverse=True):
            pat = re.compile(re.escape(hexv), re.IGNORECASE)
            out, k = pat.subn(COLORS[hexv], out)
            n += k
        # text sizes only (never touch dp layout values)
        def size_sub(m):
            nonlocal n
            val = m.group(1)
            key = val.lower()
            if key in SIZES:
                n += 1
                return m.group(0).replace(val, SIZES[key])
            return m.group(0)
        out = re.sub(r'android:textSize="([0-9.]+sp)"', size_sub, out)
        if out != src:
            f.write_text(out, encoding="utf-8")
        total += n
        print(f"{f.relative_to(ROOT.parent)}: {n} replacements")
    print(f"TOTAL {total}")

if __name__ == "__main__":
    main()
