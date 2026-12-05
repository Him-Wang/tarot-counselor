package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.text.format.DateUtils;
import android.view.Gravity;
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

        // Hide all fake/demo entries — only real sessions show
        findViewById(R.id.ar_group_1).setVisibility(View.GONE);
        findViewById(R.id.ar_group_2).setVisibility(View.GONE);
        findViewById(R.id.ar_group_3).setVisibility(View.GONE);

        // Render real sessions from local SQLite
        LinearLayout real = findViewById(R.id.ar_real);
        List<String[]> sessions = dm.loadSessions();
        if (sessions.isEmpty()) {
            TextView empty = new TextView(this);
            empty.setText("还没有占卜记录。\n去「抽牌」问一个问题，记录会留在这里。");
            empty.setTextColor(Color.parseColor("#918B9F"));
            empty.setTextSize(14);
            empty.setPadding(0, 24, 0, 24);
            real.addView(empty);
        } else {
            for (String[] s : sessions) {
                // s = {title, question, spread, cards, created}
                LinearLayout entry = new LinearLayout(this);
                entry.setOrientation(LinearLayout.VERTICAL);
                entry.setPadding(0, 16, 0, 16);
                LinearLayout.LayoutParams epl = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
                epl.setMargins(0, 0, 0, 12);
                entry.setLayoutParams(epl);
                entry.setBackgroundColor(Color.parseColor("#100E19"));

                TextView q = new TextView(this);
                q.setText(s[1]);
                q.setTextColor(Color.parseColor("#ECE8DF"));
                q.setTextSize(15);
                entry.addView(q);

                TextView meta = new TextView(this);
                String spread = s[2];
                String cards = s[3];
                meta.setText(spread + " · " + (cards.length() > 40 ? cards.substring(0, 40) + "…" : cards));
                meta.setTextColor(Color.parseColor("#918B9F"));
                meta.setTextSize(12);
                meta.setPadding(0, 6, 0, 0);
                entry.addView(meta);

                TextView tm = new TextView(this);
                tm.setText(DateUtils.formatDateTime(this, Long.parseLong(s[4]),
                    DateUtils.FORMAT_ABBREV_MONTH | DateUtils.FORMAT_SHOW_TIME));
                tm.setTextColor(Color.parseColor("#8C8698"));
                tm.setTextSize(11);
                tm.setPadding(0, 4, 0, 0);
                entry.addView(tm);

                real.addView(entry);
            }
        }

        // Export button
        View exportBtn = findViewById(R.id.ar_topbar_export);
        if (exportBtn != null) {
            exportBtn.setOnClickListener(v -> Toast.makeText(this, "档案导出：本地 SQLite 已保存", Toast.LENGTH_SHORT).show());
        }

        // Draw again button
        View drawBtn = findViewById(R.id.ar_topbar_draw);
        if (drawBtn != null) {
            drawBtn.setOnClickListener(v -> startActivity(new Intent(this, SpreadsActivity.class)));
        }
    }
}
