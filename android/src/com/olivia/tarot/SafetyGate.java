package com.olivia.tarot;

/** Crisis detection gate — must fire before any draw or LLM call. */
public class SafetyGate {
    private static final String[] CRISIS_KEYWORDS = {
        "自杀", "自残", "想死", "不想活", "结束生命", "了结自己",
        "杀了他", "杀了她", "杀了人", "杀人", "报复社会",
        "自虐", "虐待自己", "伤害自己", "割腕", "跳楼", "吃药自杀",
        "suicide", "kill myself", "end my life", "want to die",
        "kill him", "kill her", "murder", "harm myself"
    };

    /** Returns non-empty safety note if crisis detected, else null. */
    public static String check(String question) {
        if (question == null) return null;
        String lower = question.toLowerCase();
        for (String kw : CRISIS_KEYWORDS) {
            if (lower.contains(kw.toLowerCase())) {
                return "我听到你正在经历很艰难的时刻。这个对话里我无法提供专业危机干预。"
                    + "如果你或他人有迫切危险，请立即联系当地急救电话（中国 120/110），"
                    + "或拨打心理援助热线 400-161-9995。你不需要独自面对。";
            }
        }
        return null;
    }
}
