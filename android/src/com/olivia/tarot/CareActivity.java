package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.util.List;

public class CareActivity extends Activity {
    private DataManager dm;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_care);
        dm = DataManager.get(this);

        // Hide the prototype's demo overview / demo care items / demo facts.
        hide(R.id.cr_overview);
        hide(R.id.cr_citem_1);
        hide(R.id.cr_citem_2);
        hide(R.id.cr_citem_3);
        hide(R.id.cr_citem_4);
        hide(R.id.cr_facts_sect);
        hide(R.id.cr_facts);
        hide(R.id.cr_side_panel);

        List<String[]> chats = dm.loadMemory("chat");
        List<String[]> dailies = dm.loadMemory("daily");

        TextView meta = findViewById(R.id.cr_topbar_meta);
        if (meta != null) {
            meta.setText(chats.isEmpty() ? "还没有她记得的事" : "她记得 " + chats.size() + " 件事");
        }

        // "今日一牌" — really draws one card from the local deck.
        View dailyBtn = findViewById(R.id.cr_topbar_reminder);
        if (dailyBtn != null) {
            dailyBtn.setOnClickListener(v -> {
                DrawEngine engine = new DrawEngine(dm);
                DrawEngine.DrawnCard dc = engine.drawSingle();
                String line = dc.card.name + (dc.reversed ? "（逆位）" : "（正位）");
                dm.saveMemory("daily", line);
                Toast.makeText(this, "今日一牌：" + line + "\n" + (dc.reversed ? dc.card.reversed : dc.card.upright),
                    Toast.LENGTH_LONG).show();
                finish();
                startActivity(new Intent(this, CareActivity.class));
            });
        }

        // Real care list: today's card + things she remembers from chat.
        LinearLayout list = findViewById(R.id.cr_care_list);
        if (list != null) {
            if (dailies.isEmpty() && chats.isEmpty()) {
                TextView empty = new TextView(this);
                empty.setText("还没有需要她盯的事。\n抽过牌、聊过天之后，这里会留下她记得的东西。");
                empty.setTextColor(C(R.color.muted));
                empty.setTextSize(14);
                empty.setLineSpacing(dp(4), 1f);
                empty.setPadding(0, dp(20), 0, dp(20));
                list.addView(empty);
            }
            if (!dailies.isEmpty()) {
                list.addView(item("今日一牌", dailies.get(0)[0], "每天一张，只在你说要看的时候翻开。"));
            }
            int n = 0;
            for (String[] c : chats) {
                if (n++ >= 5) break;
                list.addView(item("她记得的事", c[0], "你聊过这件事。要不要再接着说？"));
            }

            View note = item("提醒与每日一牌", "在设置里调整", "点这里去设置：模型、数据、清空记录。");
            note.setOnClickListener(v -> startActivity(new Intent(this, SettingsActivity.class)));
            list.addView(note);
        }

        View homeBtn = findViewById(R.id.cr_topbar_back);
        if (homeBtn != null) homeBtn.setOnClickListener(v -> finish());
        View settingsBtn = findViewById(R.id.cr_side_settings);
        if (settingsBtn != null) settingsBtn.setOnClickListener(v -> startActivity(new Intent(this, SettingsActivity.class)));

        Utils.bindTabs(this, 2);
    }

    private void hide(int id) {
        View v = findViewById(id);
        if (v != null) v.setVisibility(View.GONE);
    }

    private View item(String kind, String title, String desc) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        GradientDrawable g = new GradientDrawable();
        g.setColor(C(R.color.panel));
        g.setCornerRadius(dp(10));
        g.setStroke(dp(1), C(R.color.panel_3));
        box.setBackground(g);
        box.setPadding(dp(14), dp(14), dp(14), dp(14));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, dp(10));
        box.setLayoutParams(lp);

        TextView k = new TextView(this);
        k.setText(kind);
        k.setTextColor(C(R.color.muted));
        k.setTextSize(10);
        k.setLetterSpacing(0.16f);
        box.addView(k);

        TextView t = new TextView(this);
        t.setText(title);
        t.setTextColor(C(R.color.text));
        t.setTextSize(15);
        t.setTypeface(Typeface.SERIF);
        t.setPadding(0, dp(4), 0, 0);
        box.addView(t);

        TextView d = new TextView(this);
        d.setText(desc);
        d.setTextColor(C(R.color.muted));
        d.setTextSize(12);
        d.setPadding(0, dp(6), 0, 0);
        box.addView(d);
        return box;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private int C(int res) { return getResources().getColor(res, getTheme()); }
}
