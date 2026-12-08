package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

public class SettingsActivity extends Activity {
    private DataManager dm;
    private int pad;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        dm = DataManager.get(this);
        pad = dp(20);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(C(R.color.bg));
        root.addView(new StarSkyView(this));

        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        root.addView(col, new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // ---- topbar ----
        LinearLayout bar = new LinearLayout(this);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(pad, dp(12), pad, dp(10));
        LinearLayout titles = new LinearLayout(this);
        titles.setOrientation(LinearLayout.VERTICAL);
        TextView t1 = new TextView(this);
        t1.setText("设置");
        t1.setTextColor(C(R.color.text));
        t1.setTextSize(20);
        t1.setTypeface(Typeface.SERIF);
        TextView t2 = new TextView(this);
        t2.setText("这台机器上的东西，都归你");
        t2.setTextColor(C(R.color.muted));
        t2.setTextSize(11);
        titles.addView(t1);
        titles.addView(t2);
        bar.addView(titles, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        TextView done = new TextView(this);
        done.setText("完成");
        done.setTextColor(C(R.color.on_gold));
        done.setTextSize(12);
        done.setPadding(dp(14), dp(7), dp(14), dp(7));
        GradientDrawable dg = new GradientDrawable();
        dg.setColor(C(R.color.gold));
        dg.setCornerRadius(dp(999));
        done.setBackground(dg);
        done.setOnClickListener(v -> { startActivity(new Intent(this, HomeActivity.class)); finish(); });
        bar.addView(done);
        col.addView(bar);

        // ---- scroll content ----
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(pad, dp(8), pad, dp(20));
        scroll.addView(content);
        col.addView(scroll, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));

        // ---- header ----
        TextView k = new TextView(this);
        k.setText("SETTINGS · 设置");
        k.setTextColor(C(R.color.gold));
        k.setTextSize(11);
        k.setLetterSpacing(0.12f);
        content.addView(k);
        TextView h = new TextView(this);
        h.setText("她的读法，和你愿意让她知道多少");
        h.setTextColor(C(R.color.text_bright));
        h.setTextSize(21);
        h.setTypeface(Typeface.SERIF);
        h.setPadding(0, dp(6), 0, 0);
        content.addView(h);
        TextView p = new TextView(this);
        p.setText("调她的读法，也调她能碰到的你的边界。");
        p.setTextColor(C(R.color.muted));
        p.setTextSize(12);
        p.setPadding(0, dp(6), 0, dp(10));
        content.addView(p);

        // ---- model card ----
        LinearLayout card = card();
        content.addView(card);
        TextView mLbl = new TextView(this);
        mLbl.setText("模型");
        mLbl.setTextColor(C(R.color.text));
        mLbl.setTextSize(14);
        mLbl.setTypeface(Typeface.SERIF);
        card.addView(mLbl);
        TextView mName = new TextView(this);
        mName.setText(dm.getApiKey().isEmpty() ? "未连接模型" : "deepseek-chat");
        mName.setTextColor(C(R.color.gold_bright));
        mName.setTextSize(15);
        mName.setPadding(0, dp(8), 0, 0);
        card.addView(mName);
        TextView mNote = new TextView(this);
        mNote.setText("牌在本地抽。模型只负责把牌面讲成一段话；不填 key 时用内置模板解读。");
        mNote.setTextColor(C(R.color.muted));
        mNote.setTextSize(11);
        mNote.setPadding(0, dp(6), 0, 0);
        card.addView(mNote);

        card.addView(label("API KEY"));
        final EditText keyIn = field(-1, true);
        keyIn.setHint("sk-...");
        keyIn.setText(dm.getApiKey());
        card.addView(keyIn);

        card.addView(label("ENDPOINT"));
        final EditText epIn = field(-1, false);
        epIn.setText(dm.getEndpoint());
        card.addView(epIn);

        TextView save = goldButton("保存并测试");
        card.addView(save);
        save.setOnClickListener(v -> {
            dm.setApiKey(keyIn.getText().toString().trim());
            String e = epIn.getText().toString().trim();
            if (!e.isEmpty()) dm.setEndpoint(e);
            Toast.makeText(this, "已保存", Toast.LENGTH_SHORT).show();
            new LlmClient(dm).chat("只回复两个字：可以。", "测试连接", new java.util.ArrayList<>(),
                new LlmClient.Callback() {
                    @Override public void onToken(String text) {}
                    @Override public void onDone(String fullText) {
                        Toast.makeText(SettingsActivity.this, "连接正常", Toast.LENGTH_SHORT).show();
                    }
                    @Override public void onError(String err) {
                        Toast.makeText(SettingsActivity.this, "连接失败：" + err, Toast.LENGTH_LONG).show();
                    }
                });
        });

        // ---- machine ----
        LinearLayout machine = card();
        content.addView(machine);
        machine.addView(sectionTitle("这台机器"));
        machine.addView(kv("牌库", dm.deck.size() + " 张"));
        machine.addView(kv("牌阵", dm.spreads.size() + " 种"));
        machine.addView(kv("档案", "本地 · " + dm.loadSessions().size() + " 次"));
        machine.addView(kv("记忆", "本地 · " + dm.loadMemory("chat").size() + " 条"));
        machine.addView(kv("上传", "未开启 · 不出这台手机"));

        // ---- danger ----
        LinearLayout danger = card();
        danger.setBackground(softBg(C(R.color.danger_soft), C(R.color.danger)));
        content.addView(danger);
        danger.addView(sectionTitle("整理数据"));
        TextView clearChat = quietButton("清空对话记录");
        danger.addView(clearChat);
        clearChat.setOnClickListener(v -> {
            dm.memoryDb().execSQL("DELETE FROM memory WHERE kind='chat'");
            Toast.makeText(this, "对话记录已清空", Toast.LENGTH_SHORT).show();
        });
        TextView clearAll = quietButton("清空全部档案与记忆");
        danger.addView(clearAll);
        clearAll.setOnClickListener(v -> {
            dm.memoryDb().execSQL("DELETE FROM sessions");
            dm.memoryDb().execSQL("DELETE FROM memory");
            Toast.makeText(this, "全部档案与记忆已清空", Toast.LENGTH_SHORT).show();
        });

        // ---- tabbar：与其他页共用同一份，选中「设置」 ----
        LinearLayout tabbar = (LinearLayout) getLayoutInflater().inflate(R.layout.tabbar, col, false);
        col.addView(tabbar, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(56)));
        Utils.bindTabs(this, tabbar, 4, v -> {
            int idx = tabbar.indexOfChild(v);
            Utils.nav(this, idx);
        });

        setContentView(root);
    }

    // ---------- helpers ----------
    private LinearLayout card() {
        LinearLayout c = new LinearLayout(this);
        c.setOrientation(LinearLayout.VERTICAL);
        c.setPadding(dp(16), dp(14), dp(16), dp(16));
        c.setBackground(softBg(C(R.color.panel), C(R.color.panel_3)));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, dp(10), 0, 0);
        c.setLayoutParams(lp);
        return c;
    }

    private GradientDrawable softBg(int fill, int line) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(fill);
        g.setCornerRadius(dp(12));
        g.setStroke(dp(1), line);
        return g;
    }

    private TextView sectionTitle(String s) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextColor(C(R.color.text));
        t.setTextSize(14);
        t.setTypeface(Typeface.SERIF);
        t.setPadding(0, 0, 0, dp(6));
        return t;
    }

    private TextView label(String s) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextColor(C(R.color.muted));
        t.setTextSize(10);
        t.setLetterSpacing(0.18f);
        t.setPadding(0, dp(12), 0, dp(4));
        return t;
    }

    private EditText field(int widthDp, boolean secret) {
        EditText e = new EditText(this);
        e.setTextSize(13);
        e.setTextColor(C(R.color.text));
        e.setSingleLine(true);
        e.setBackground(softBg(C(R.color.bg_deep), C(R.color.line_solid)));
        e.setPadding(dp(12), dp(10), dp(12), dp(10));
        if (secret) e.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(46));
        lp.setMargins(0, dp(2), 0, 0);
        e.setLayoutParams(lp);
        return e;
    }

    private TextView goldButton(String s) {
        TextView b = new TextView(this);
        b.setText(s);
        b.setTextColor(C(R.color.on_gold));
        b.setTextSize(13);
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(18), dp(11), dp(18), dp(11));
        GradientDrawable g = new GradientDrawable();
        g.setColor(C(R.color.gold));
        g.setCornerRadius(dp(999));
        b.setBackground(g);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, dp(12), 0, 0);
        b.setLayoutParams(lp);
        return b;
    }

    private TextView quietButton(String s) {
        TextView b = new TextView(this);
        b.setText(s);
        b.setTextColor(C(R.color.text_2));
        b.setTextSize(13);
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(16), dp(11), dp(16), dp(11));
        b.setBackground(softBg(C(R.color.panel_2), C(R.color.line_solid)));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, dp(8), 0, 0);
        b.setLayoutParams(lp);
        return b;
    }

    private LinearLayout kv(String k, String v) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(0, dp(5), 0, dp(5));
        TextView kt = new TextView(this);
        kt.setText(k);
        kt.setTextColor(C(R.color.muted));
        kt.setTextSize(12);
        kt.setLayoutParams(new LinearLayout.LayoutParams(dp(76), ViewGroup.LayoutParams.WRAP_CONTENT));
        TextView vt = new TextView(this);
        vt.setText(v);
        vt.setTextColor(C(R.color.text_2));
        vt.setTextSize(13);
        row.addView(kt);
        row.addView(vt);
        return row;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private int C(int res) { return getResources().getColor(res, getTheme()); }
}
