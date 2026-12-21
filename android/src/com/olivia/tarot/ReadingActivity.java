package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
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

/**
 * 这副牌在读 —— 对齐网页 #/reading 的「点牌切换」交互：
 * 顶部一排牌（点哪张切到哪张），下面固定四层（牌本身 / 牌阵位置 / 你的问题 / 你的情境）
 * 跟着当前选中的牌走；再下面是一句「画龙点睛」和「下一步」。
 */
public class ReadingActivity extends Activity {
    private DataManager dm;
    private String question;
    private String spreadName;
    private final List<Card> cards = new ArrayList<>();
    private final List<Boolean> reversed = new ArrayList<>();
    private final List<View> stripCols = new ArrayList<>();

    private LinearLayout content;
    private LinearLayout layersBox;
    private final List<TextView> layerBodies = new ArrayList<>();
    private TextView pullText;
    private int active = 0;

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

        if (names != null) {
            for (int i = 0; i < names.length; i++) {
                Card c = dm.cardByName(names[i]);
                if (c != null) { cards.add(c); reversed.add(rev != null && i < rev.length && rev[i]); }
            }
        }
        if (cards.isEmpty() && storedCards != null) {
            String[] parts = storedCards.split("·");
            for (String p : parts) {
                String t = p.trim();
                boolean r = t.contains("逆");
                t = t.replace("（正位）", "").replace("（逆位）", "").replace("· 逆", "").replace(" · 逆", "").trim();
                Card c = dm.cardByName(t);
                if (c != null) { cards.add(c); reversed.add(r); }
            }
        }

        buildTitle();
        if (!cards.isEmpty()) buildStrip();
        buildLayers();
        buildPull();
        buildNext();
        buildBoundary();

        if (names != null) {
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < cards.size(); i++) {
                if (i > 0) sb.append(" · ");
                sb.append(cards.get(i).name).append(reversed.get(i) ? "（逆位）" : "（正位）");
            }
            dm.saveSession("reading", question == null ? "" : question, spreadName, sb.toString());
        }

        View reshuffle = findViewById(R.id.reshuffleBtn);
        if (reshuffle != null) reshuffle.setOnClickListener(v ->
            startActivity(new Intent(this, DrawActivity.class).putExtra("spread", spreadName)));

        Utils.bindTabs(this, 1);

        if (!cards.isEmpty() && dm.getApiKey() != null && !dm.getApiKey().isEmpty()) {
            askModel();
        }
        renderActive();
    }

    private void buildTitle() {
        TextView h = new TextView(this);
        h.setText("这副牌在读");
        h.setTextColor(C(R.color.gold_bright));
        h.setTypeface(Typeface.SERIF);
        h.setTextSize(24);
        h.setPadding(0, dp(6), 0, dp(2));
        content.addView(h);

        TextView sub = new TextView(this);
        sub.setText(spreadName + " · " + cards.size() + " 张");
        sub.setTextColor(C(R.color.muted));
        sub.setTextSize(12);
        content.addView(sub);

        if (question != null && !question.isEmpty()) {
            TextView q = new TextView(this);
            q.setText("「" + question + "」");
            q.setTextColor(C(R.color.text_2));
            q.setTextSize(14);
            q.setPadding(0, dp(10), 0, dp(12));
            content.addView(q);
        }
    }

    private void buildStrip() {
        HorizontalScrollView hs = new HorizontalScrollView(this);
        hs.setHorizontalScrollBarEnabled(false);
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(0, 0, 0, dp(8));

        for (int i = 0; i < cards.size(); i++) {
            final int idx = i;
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
            if (reversed.get(i)) img.setRotation(180f);
            col.addView(img);
            CardBitmap.load(this, cards.get(i).image, img, dp(54), dp(92));

            TextView nm = new TextView(this);
            nm.setText((i + 1) + " · " + cards.get(i).name);
            nm.setTextColor(C(R.color.muted));
            nm.setTextSize(10);
            nm.setGravity(Gravity.CENTER);
            nm.setPadding(0, dp(4), 0, 0);
            col.addView(nm);

            col.setOnClickListener(v -> { active = idx; renderActive(); });
            row.addView(col);
            stripCols.add(col);
        }
        hs.addView(row);
        content.addView(hs);
    }

    /** 四层解读容器：固定 4 个 label+body，随 active 切换内容。 */
    private void buildLayers() {
        layersBox = new LinearLayout(this);
        layersBox.setOrientation(LinearLayout.VERTICAL);
        content.addView(layersBox, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        String[] labels = {"01 · 牌本身", "02 · 牌阵位置", "03 · 你的问题", "04 · 你的情境"};
        for (String label : labels) {
            TextView h = new TextView(this);
            h.setText(label);
            h.setTextColor(C(R.color.gold));
            h.setTextSize(12);
            h.setLetterSpacing(0.12f);
            h.setPadding(0, dp(14), 0, dp(6));
            layersBox.addView(h);

            TextView t = new TextView(this);
            t.setTextColor(C(R.color.text_2));
            t.setTextSize(15);
            t.setLineSpacing(dp(6), 1f);
            layersBox.addView(t);
            layerBodies.add(t);
        }
    }

    private void buildPull() {
        pullText = new TextView(this);
        pullText.setTextColor(C(R.color.gold_bright));
        pullText.setTextSize(15);
        pullText.setTypeface(Typeface.SERIF);
        GradientDrawable g = new GradientDrawable();
        g.setColor(C(R.color.panel_2));
        g.setCornerRadius(dp(10));
        g.setStroke(dp(1), C(R.color.line_solid));
        pullText.setBackground(g);
        pullText.setPadding(dp(14), dp(14), dp(14), dp(14));
        LinearLayout.LayoutParams plp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        plp.setMargins(0, dp(16), 0, dp(16));
        pullText.setLayoutParams(plp);
        content.addView(pullText);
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

    /** 根据 active 刷新四层 + 画龙点睛 + 顶部选中态。 */
    private void renderActive() {
        if (cards.isEmpty()) {
            layerBodies.get(0).setText("档案里只留下了牌名，牌义没能取到。");
            layerBodies.get(1).setText("重新抽一次就能看到完整解读。");
            return;
        }
        int i = Math.min(active, cards.size() - 1);
        Card c = cards.get(i);
        boolean r = reversed.get(i);
        Spread sp = dm.spreadByName(spreadName);
        String posName = sp != null && i < sp.positions.length ? sp.positions[i].name : "当前位置";
        String posQ = sp != null && i < sp.positions.length ? sp.positions[i].question : "";

        layerBodies.get(0).setText(c.name + (r ? "（逆位）" : "（正位）") + "　" + (r ? c.reversed : c.upright));
        layerBodies.get(1).setText("放在「" + posName + "」这一格。它在问：" + posQ
            + " 这一格说的是这一格的事，不是整件事的结论。");
        layerBodies.get(2).setText(question != null && !question.isEmpty()
            ? "回应「" + question + "」时，这张牌先说的是你此刻站在哪里，而不是替你挑答案。"
            : "你还没有把问题写下来，这一格便先就事论事地看。");
        layerBodies.get(3).setText("把它放回你最近正在经历的那件事里：它提示的往往不是一个答案，而是一个别忽略的地方。");

        String line = r ? c.reversed : c.upright;
        int cut = line.indexOf('。');
        pullText.setText("　" + (cut > 6 ? line.substring(0, cut + 1) : line));

        for (int k = 0; k < stripCols.size(); k++) {
            View col = stripCols.get(k);
            boolean on = k == i;
            col.setAlpha(on ? 1f : 0.55f);
            col.setBackgroundResource(on ? R.drawable.card_bg : 0);
        }
    }

    /** 让配置好的模型给当前这副牌做整体解读，返回的四层填到当前选中那张牌。 */
    private void askModel() {
        // 危机闸门（代码级，早于 LLM 调用）：问题带危机表达就不调模型。
        String crisis = SafetyGate.check(question);
        if (crisis != null) {
            new android.app.AlertDialog.Builder(this)
                .setTitle("Olivia")
                .setMessage(crisis)
                .setPositiveButton("好", null)
                .setCancelable(false)
                .show();
            return;
        }
        StringBuilder sb = new StringBuilder();
        Spread sp = dm.spreadByName(spreadName);
        for (int i = 0; i < cards.size(); i++) {
            sb.append(i + 1).append(". ").append(cards.get(i).name).append(reversed.get(i) ? "（逆位）" : "（正位）");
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
                @Override public void onDone(String fullText) { fillLayers(fullText); }
                @Override public void onError(String err) {
                    Toast.makeText(ReadingActivity.this, "模型未连上，先看本地牌义", Toast.LENGTH_SHORT).show();
                }
            });
    }

    private void fillLayers(String text) {
        List<String> out = new ArrayList<>();
        StringBuilder cur = null;
        for (String line : text.split("\n")) {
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
