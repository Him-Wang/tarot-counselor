package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.graphics.BitmapFactory;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;

public class ReadingActivity extends Activity {
    private DataManager dm;
    private final List<TextView> layerBodies = new ArrayList<>();
    private String question;
    private String spreadName;
    private String cardsLine = "";
    private LinearLayout content;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_reading);
        dm = DataManager.get(this);

        question = getIntent().getStringExtra("question");
        spreadName = getIntent().getStringExtra("spread");
        if (spreadName == null) spreadName = "二选一";
        String[] names = getIntent().getStringArrayExtra("cardNames");
        boolean[] rev = getIntent().getBooleanArrayExtra("cardRev");
        String storedCards = getIntent().getStringExtra("cards");

        content = findViewById(R.id.readContent);
        TextView crumb = findViewById(R.id.readCrumb);
        if (crumb != null) crumb.setText(spreadName + " · 这副牌在读");

        List<Card> cards = new ArrayList<>();
        List<Boolean> reversed = new ArrayList<>();
        if (names != null) {
            for (int i = 0; i < names.length; i++) {
                Card c = dm.cardByName(names[i]);
                if (c != null) { cards.add(c); reversed.add(rev != null && i < rev.length && rev[i]); }
            }
        }
        if (cards.isEmpty() && storedCards != null) {
            // Reopened from archive: rebuild from stored card names.
            String[] parts = storedCards.split("·");
            for (String p : parts) {
                String t = p.trim();
                boolean r = t.contains("逆");
                t = t.replace("（正位）", "").replace("（逆位）", "").replace("· 逆", "").replace(" · 逆", "").trim();
                Card c = dm.cardByName(t);
                if (c != null) { cards.add(c); reversed.add(r); }
            }
        }

        buildTitle(cards.size());
        if (!cards.isEmpty()) buildStrip(cards, reversed);
        buildLayers(cards, reversed);
        buildNext();
        buildBoundary();

        // Archive: only when this is a fresh reading (not reopened from archive).
        if (names != null) {
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < cards.size(); i++) {
                if (i > 0) sb.append(" · ");
                sb.append(cards.get(i).name).append(reversed.get(i) ? "（逆位）" : "（正位）");
            }
            cardsLine = sb.toString();
            dm.saveSession("reading", question == null ? "" : question, spreadName, cardsLine);
        }

        View reshuffle = findViewById(R.id.reshuffleBtn);
        if (reshuffle != null) reshuffle.setOnClickListener(v ->
            startActivity(new Intent(this, DrawActivity.class).putExtra("spread", spreadName)));

        Utils.bindTabs(this, 1);

        // Real interpretation via the user's own model key, when configured.
        if (dm.getApiKey() != null && !dm.getApiKey().isEmpty() && !cards.isEmpty()) {
            askModel(cards, reversed);
        }
    }

    private void buildTitle(int n) {
        TextView h = new TextView(this);
        h.setText("这副牌在读");
        h.setTextColor(C(R.color.gold_bright));
        h.setTypeface(Typeface.SERIF);
        h.setTextSize(24);
        h.setPadding(0, dp(6), 0, dp(2));
        content.addView(h);

        TextView sub = new TextView(this);
        sub.setText(spreadName + " · " + n + " 张");
        sub.setTextColor(C(R.color.muted));
        sub.setTextSize(12);
        content.addView(sub);

        if (question != null && !question.isEmpty()) {
            TextView q = new TextView(this);
            q.setText("「" + question + "」");
            q.setTextColor(C(R.color.text_2));
            q.setTextSize(14);
            q.setPadding(0, dp(10), 0, dp(14));
            content.addView(q);
        } else {
            TextView pad = new TextView(this);
            pad.setHeight(dp(12));
            content.addView(pad);
        }
    }

    private void buildStrip(List<Card> cards, List<Boolean> rev) {
        HorizontalScrollView hs = new HorizontalScrollView(this);
        hs.setHorizontalScrollBarEnabled(false);
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(0, 0, 0, dp(16));

        for (int i = 0; i < cards.size(); i++) {
            LinearLayout col = new LinearLayout(this);
            col.setOrientation(LinearLayout.VERTICAL);
            col.setGravity(Gravity.CENTER_HORIZONTAL);
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT);
            clp.setMargins(0, 0, dp(8), 0);
            col.setLayoutParams(clp);

            ImageView img = new ImageView(this);
            img.setScaleType(ImageView.ScaleType.FIT_CENTER);
            LinearLayout.LayoutParams ilp = new LinearLayout.LayoutParams(dp(54), dp(92));
            img.setLayoutParams(ilp);
            if (rev.get(i)) img.setRotation(180f);
            try {
                String p = cards.get(i).image;
                if (p.startsWith("cards/")) p = p.substring(6);
                android.graphics.Bitmap bmp = BitmapFactory.decodeStream(getAssets().open(p));
                if (bmp != null) img.setImageBitmap(bmp);
            } catch (Exception ignored) {}
            col.addView(img);

            TextView nm = new TextView(this);
            nm.setText(cards.get(i).name);
            nm.setTextColor(C(R.color.muted));
            nm.setTextSize(10);
            nm.setGravity(Gravity.CENTER);
            nm.setPadding(0, dp(4), 0, 0);
            col.addView(nm);

            row.addView(col);
        }
        hs.addView(row);
        content.addView(hs);
    }

    private void buildLayers(List<Card> cards, List<Boolean> rev) {
        if (cards.isEmpty()) {
            layer("01 · 牌本身", "档案里只留下了牌名，牌义没能取到。");
            layer("02 · 牌阵位置", "重新抽一次就能看到完整解读。");
            return;
        }
        Card first = cards.get(0);
        boolean r = rev.get(0);
        Spread sp = dm.spreadByName(spreadName);
        String posName = sp != null && sp.positions.length > 0 ? sp.positions[0].name : "当前位置";
        String posQ = sp != null && sp.positions.length > 0 ? sp.positions[0].question : "";

        layer("01 · 牌本身",
            first.name + (r ? "（逆位）" : "（正位）") + "。" + (r ? first.reversed : first.upright));
        layer("02 · 牌阵位置",
            "放在「" + posName + "」这一格。" + posQ + " 它在说的是这一格的事，不是整件事的结论。");
        layer("03 · 你的问题",
            question != null && !question.isEmpty()
                ? "你说「" + question + "」。牌面先回应的是你此刻站在哪里，而不是替你挑一个答案。"
                : "你还没有把问题写下来。把最想问的那一句留在这里，解读会更贴。");
        layer("04 · 你的情境",
            "最近是什么让你不得不想清楚这件事？先把它写下来，牌不会替你决定，但能帮你看清在犹豫什么。");

        TextView pull = new TextView(this);
        String line = r ? first.reversed : first.upright;
        int cut = line.indexOf('。');
        pull.setText("　" + (cut > 6 ? line.substring(0, cut + 1) : line));
        pull.setTextColor(C(R.color.gold_bright));
        pull.setTextSize(15);
        pull.setTypeface(Typeface.SERIF);
        GradientDrawable g = new GradientDrawable();
        g.setColor(C(R.color.panel_2));
        g.setCornerRadius(dp(10));
        g.setStroke(dp(1), C(R.color.line_solid));
        pull.setBackground(g);
        pull.setPadding(dp(14), dp(14), dp(14), dp(14));
        LinearLayout.LayoutParams plp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        plp.setMargins(0, dp(8), 0, dp(16));
        pull.setLayoutParams(plp);
        content.addView(pull);
    }

    private void buildNext() {
        TextView h = new TextView(this);
        h.setText("下一步");
        h.setTextColor(C(R.color.gold));
        h.setTextSize(13);
        h.setLetterSpacing(0.1f);
        h.setPadding(0, dp(4), 0, 0);
        content.addView(h);

        TextView body = new TextView(this);
        body.setText("不要把牌当成答案。挑一件今天能做完的小事，把问题往前推一格。");
        body.setTextColor(C(R.color.text_2));
        body.setTextSize(14);
        body.setLineSpacing(dp(4), 1f);
        body.setPadding(0, dp(6), 0, dp(16));
        content.addView(body);
    }

    private void buildBoundary() {
        TextView b = new TextView(this);
        b.setText("安全边界：不预测具体事件，不替你决定。需要帮助请拨打心理援助热线。");
        b.setTextColor(C(R.color.muted_2));
        b.setTextSize(11);
        b.setLineSpacing(dp(3), 1f);
        content.addView(b);
    }

    private void layer(String label, String body) {
        TextView h = new TextView(this);
        h.setText(label);
        h.setTextColor(C(R.color.gold));
        h.setTextSize(12);
        h.setLetterSpacing(0.12f);
        h.setPadding(0, dp(14), 0, dp(6));
        content.addView(h);

        TextView t = new TextView(this);
        t.setText(body);
        t.setTextColor(C(R.color.text_2));
        t.setTextSize(15);
        t.setLineSpacing(dp(6), 1f);
        content.addView(t);
        layerBodies.add(t);
    }

    /** Ask the user's configured model for a four-layer reading, then fill the layers. */
    private void askModel(List<Card> cards, List<Boolean> rev) {
        StringBuilder sb = new StringBuilder();
        Spread sp = dm.spreadByName(spreadName);
        for (int i = 0; i < cards.size(); i++) {
            sb.append(i + 1).append(". ").append(cards.get(i).name).append(rev.get(i) ? "（逆位）" : "（正位）");
            if (sp != null && i < sp.positions.length) sb.append("，位置：").append(sp.positions[i].name);
            sb.append("\n");
        }
        String prompt = "牌阵：" + spreadName + "\n问题：" + (question == null ? "（未写）" : question)
            + "\n牌面：\n" + sb
            + "\n请按四层各写一段，每段 60 字以内，段首用 1./2./3./4. 编号："
            + "1 牌本身（牌义） 2 牌阵位置（这一格代表什么） 3 你的问题（回应问题） 4 你的情境（给一句可执行的下一步）。"
            + "不要预测具体事件或日期，不替用户做决定。";

        new LlmClient(dm).chat(
            "你是奥莉薇娅，一位温和克制的塔罗咨询师。不做医疗法律财务建议，不通灵，不替人决定。",
            prompt, new ArrayList<>(), new LlmClient.Callback() {
                @Override public void onToken(String text) {}
                @Override public void onDone(String fullText) {
                    fillLayers(fullText);
                }
                @Override public void onError(String err) {
                    Toast.makeText(ReadingActivity.this, "模型未连上，先看本地牌义", Toast.LENGTH_SHORT).show();
                }
            });
    }

    private void fillLayers(String text) {
        String[] lines = text.split("\n");
        int idx = 0;
        StringBuilder cur = null;
        List<String> out = new ArrayList<>();
        for (String line : lines) {
            String t = line.trim();
            if (t.matches("^[1-4][.、).].*") || t.matches("^[1-4] .*")) {
                if (cur != null) out.add(cur.toString().trim());
                cur = new StringBuilder(t.replaceFirst("^[1-4][.、).]?\\s*", ""));
            } else if (cur != null && !t.isEmpty()) {
                cur.append(t);
            }
        }
        if (cur != null) out.add(cur.toString().trim());
        for (int i = 0; i < out.size() && i < layerBodies.size(); i++) {
            layerBodies.get(i).setText(out.get(i));
        }
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private int C(int res) { return getResources().getColor(res, getTheme()); }
}
