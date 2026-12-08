package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.format.DateUtils;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.util.List;

public class ArchiveActivity extends Activity {
    private DataManager dm;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_archive);
        dm = DataManager.get(this);

        // Hide the prototype's demo entries and demo statistics: only real data shows.
        hide(R.id.ar_group_1);
        hide(R.id.ar_group_2);
        hide(R.id.ar_group_3);
        hide(R.id.ar_bars);
        hide(R.id.ar_most);

        List<String[]> sessions = dm.loadSessions();

        // Topbar meta: real counts only.
        TextView meta = findViewById(R.id.ar_topbar_meta);
        if (meta != null) {
            if (sessions.isEmpty()) {
                meta.setText("还没有记录");
            } else {
                long first = Long.parseLong(sessions.get(sessions.size() - 1)[4]);
                meta.setText(sessions.size() + " 次 · 从 "
                    + DateUtils.formatDateTime(this, first, DateUtils.FORMAT_ABBREV_MONTH));
            }
        }

        LinearLayout real = findViewById(R.id.ar_real);
        if (sessions.isEmpty()) {
            TextView empty = new TextView(this);
            empty.setText("还没有占卜记录。\n去「抽牌」问一个问题，记录会留在这里。");
            empty.setTextColor(Color.parseColor("#918B9F"));
            empty.setTextSize(14);
            empty.setLineSpacing(dp(4), 1f);
            empty.setPadding(0, dp(24), 0, dp(24));
            real.addView(empty);
        } else {
            for (String[] s : sessions) {
                real.addView(entryView(s));
            }
        }

        // Real stats block replaces the demo numbers.
        LinearLayout stats = findViewById(R.id.ar_stats);
        if (stats != null) {
            stats.removeAllViews();
            int n = sessions.size();
            int mostSpread = 0;
            String mostName = "—";
            java.util.HashMap<String, Integer> spreadCount = new java.util.HashMap<>();
            int totalCards = 0;
            for (String[] s : sessions) {
                int c = spreadCount.containsKey(s[2]) ? spreadCount.get(s[2]) : 0;
                spreadCount.put(s[2], c + 1);
                if (c + 1 > mostSpread) { mostSpread = c + 1; mostName = s[2]; }
                totalCards += countCards(s[3]);
            }
            statRow(stats, "抽牌次数", String.valueOf(n));
            statRow(stats, "最常用牌阵", mostName + " " + mostSpread);
            statRow(stats, "留存天数", n == 0 ? "0" : String.valueOf(days(sessions)));
            statRow(stats, "平均牌数", n == 0 ? "0" : String.format("%.1f", totalCards / (float) n));
        }

        View exportBtn = findViewById(R.id.ar_topbar_export);
        if (exportBtn != null) {
            exportBtn.setOnClickListener(v -> Toast.makeText(this,
                "档案保存在本机 SQLite（" + sessions.size() + " 次），可在此直接查看", Toast.LENGTH_SHORT).show());
        }
        View drawBtn = findViewById(R.id.ar_topbar_draw);
        if (drawBtn != null) {
            drawBtn.setOnClickListener(v -> startActivity(new Intent(this, DrawActivity.class)));
        }

        // Filters: real behaviour — all / drawn / starred (no star feature yet → 0).
        View segAll = findViewById(R.id.ar_seg_all);
        View segDrawn = findViewById(R.id.ar_seg_drawn);
        View segStar = findViewById(R.id.ar_seg_star);
        int n = sessions.size();
        if (segAll instanceof TextView) ((TextView) segAll).setText("全部 " + n);
        if (segDrawn instanceof TextView) ((TextView) segDrawn).setText("抽过牌 " + n);
        if (segStar instanceof TextView) ((TextView) segStar).setText("存了星标 0");
        if (segAll != null) segAll.setOnClickListener(v -> Toast.makeText(this, "共 " + n + " 次", Toast.LENGTH_SHORT).show());
        if (segDrawn != null) segDrawn.setOnClickListener(v -> Toast.makeText(this, "抽过牌的 " + n + " 次", Toast.LENGTH_SHORT).show());
        if (segStar != null) segStar.setOnClickListener(v -> Toast.makeText(this, "星标功能还没做", Toast.LENGTH_SHORT).show());

        Utils.bindTabs(this, 3);
    }

    private void hide(int id) {
        View v = findViewById(id);
        if (v != null) v.setVisibility(View.GONE);
    }

    private View entryView(String[] s) {
        LinearLayout entry = new LinearLayout(this);
        entry.setOrientation(LinearLayout.VERTICAL);
        entry.setPadding(dp(14), dp(14), dp(14), dp(14));
        GradientDrawable g = new GradientDrawable();
        g.setColor(C(R.color.panel));
        g.setCornerRadius(dp(10));
        g.setStroke(dp(1), C(R.color.panel_3));
        entry.setBackground(g);
        LinearLayout.LayoutParams epl = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        epl.setMargins(0, 0, 0, dp(10));
        entry.setLayoutParams(epl);

        TextView q = new TextView(this);
        q.setText(s[1] == null || s[1].isEmpty() ? "（没有留下问题）" : s[1]);
        q.setTextColor(C(R.color.text));
        q.setTextSize(15);
        entry.addView(q);

        TextView meta = new TextView(this);
        String cards = s[3] == null ? "" : s[3];
        if (cards.contains("$DrawnCard")) cards = "（早期记录，牌名未存下）";
        meta.setText(s[2] + " · " + cards);
        meta.setTextColor(C(R.color.muted));
        meta.setTextSize(12);
        meta.setLineSpacing(dp(3), 1f);
        meta.setPadding(0, dp(6), 0, 0);
        entry.addView(meta);

        TextView tm = new TextView(this);
        tm.setText(DateUtils.formatDateTime(this, Long.parseLong(s[4]),
            DateUtils.FORMAT_ABBREV_MONTH | DateUtils.FORMAT_SHOW_TIME));
        tm.setTextColor(C(R.color.muted_2));
        tm.setTextSize(11);
        tm.setPadding(0, dp(6), 0, 0);
        entry.addView(tm);

        entry.setOnClickListener(v -> {
            Intent i = new Intent(this, ReadingActivity.class);
            i.putExtra("question", s[1]);
            i.putExtra("spread", s[2]);
            i.putExtra("cards", s[3]);
            startActivity(i);
        });
        return entry;
    }

    private int countCards(String cards) {
        if (cards == null || cards.isEmpty()) return 0;
        return cards.split("·").length;
    }

    private int days(List<String[]> sessions) {
        long first = Long.parseLong(sessions.get(sessions.size() - 1)[4]);
        return (int) Math.max(1, (System.currentTimeMillis() - first) / 86400000L);
    }

    private void statRow(LinearLayout parent, String k, String v) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(0, dp(6), 0, dp(6));
        TextView kt = new TextView(this);
        kt.setText(k);
        kt.setTextColor(C(R.color.text_2));
        kt.setTextSize(12);
        kt.setLayoutParams(new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        TextView vt = new TextView(this);
        vt.setText(v);
        vt.setTextColor(C(R.color.gold_bright));
        vt.setTextSize(14);
        vt.setTypeface(android.graphics.Typeface.MONOSPACE);
        row.addView(kt);
        row.addView(vt);
        parent.addView(row);
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private int C(int res) { return getResources().getColor(res, getTheme()); }
}
