package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.util.ArrayList;
import java.util.List;

/**
 * 抽牌舞台。对齐网页 dialog#stageDialog：
 *  - 顶部 kicker「牌阵」+ 26sp 宋体牌阵名 + 一行说明 + 关闭按钮
 *  - 中部 150dp 弧形牌堆（deckArc），按牌阵位置数沿弧线摆牌背
 *  - 牌位网格按 spread.positions 动态生成，不再是写死的 2×3
 *  - 底部一行提示 + 四个按钮，下面接统一 TabBar
 */
public class DrawActivity extends Activity {
    private DataManager dm;
    private DrawEngine engine;
    private List<DrawEngine.DrawnCard> drawn = new ArrayList<>();
    private String question;
    private String spreadName;
    private Spread finalSpread;
    private int nextSlot = 0;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_draw);
        dm = DataManager.get(this);
        engine = new DrawEngine(dm);

        question = getIntent().getStringExtra("question");
        spreadName = getIntent().getStringExtra("spread");
        if (spreadName == null) spreadName = "二选一";
        finalSpread = dm.spreadByName(spreadName);

        // 危机闸门（代码级，早于抽牌）：问题带危机表达就不进抽牌台。
        String crisis = SafetyGate.check(question);
        if (crisis != null) {
            new android.app.AlertDialog.Builder(this)
                .setTitle("Olivia")
                .setMessage(crisis)
                .setPositiveButton("好", (d, w) -> finish())
                .setCancelable(false)
                .show();
            return;
        }

        ((TextView) findViewById(R.id.stageHeading)).setText(spreadName);
        ((TextView) findViewById(R.id.stageSub)).setText(
            finalSpread == null ? "把注意力放在你的问题上" : finalSpread.desc);

        renderDeckArc();
        renderSlots();
        updateCounter();

        findViewById(R.id.randomBtn).setOnClickListener(v -> {
            drawn = engine.draw(finalSpread);
            nextSlot = drawn.size();
            renderSlots();
            updateCounter();
            Toast.makeText(this, "已抽 " + nextSlot + " 张", Toast.LENGTH_SHORT).show();
        });

        findViewById(R.id.undoBtn).setOnClickListener(v -> {
            if (nextSlot > 0) {
                nextSlot--;
                if (!drawn.isEmpty()) drawn.remove(drawn.size() - 1);
                renderSlots();
                updateCounter();
            } else {
                Toast.makeText(this, "还没有牌可以撤回", Toast.LENGTH_SHORT).show();
            }
        });

        findViewById(R.id.askBtn).setOnClickListener(v -> goReading());
        findViewById(R.id.spreadBtn).setOnClickListener(v ->
            startActivity(new Intent(this, SpreadsActivity.class)));
        findViewById(R.id.stageClose).setOnClickListener(v ->
            startActivity(new Intent(this, HomeActivity.class)));

        Utils.bindTabs(this, 1);
    }

    /** 沿弧线摆牌背：数量 = 牌阵位置数（上限 12），点一下即抽下一张。 */
    private void renderDeckArc() {
        FrameLayout arc = findViewById(R.id.deckArc);
        if (arc == null) return;
        arc.removeAllViews();
        int n = finalSpread == null ? 3 : Math.min(finalSpread.positions.length, 12);
        if (n < 1) n = 1;
        int arcW = Math.min(dp(320), getResources().getDisplayMetrics().widthPixels - dp(64));
        int cy = dp(120);
        int spreadPx = Math.min(arcW, dp(46) * n);
        for (int i = 0; i < n; i++) {
            final int idx = i;
            float t = n == 1 ? 0.5f : (float) i / (n - 1);
            float x = arcW * t;
            // 抛物线：中间高、两边低
            float y = cy - dp(34) * (1.0f - (float) Math.pow(2 * t - 1, 2));
            float rot = (t - 0.5f) * 26f;

            ImageView card = new ImageView(this);
            card.setBackgroundResource(R.drawable.card_back);
            card.setImageResource(R.drawable.ic_card_glyph);
            card.setScaleType(ImageView.ScaleType.CENTER);
            card.setClickable(true);
            card.setOnClickListener(v -> pickFromDeck(idx));
            FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(dp(46), dp(78));
            lp.leftMargin = Math.round(x - dp(23));
            lp.topMargin = Math.round(y - dp(39));
            lp.gravity = Gravity.TOP | Gravity.START;
            card.setLayoutParams(lp);
            card.setRotation(rot);
            arc.addView(card);
        }
    }

    private void pickFromDeck(int idx) {
        if (finalSpread == null) return;
        if (drawn.size() < finalSpread.positions.length) {
            drawn = engine.draw(finalSpread);
            nextSlot = Math.min(idx + 1, drawn.size());
        } else {
            nextSlot = Math.min(idx + 1, drawn.size());
        }
        renderSlots();
        updateCounter();
    }

    /** 按牌阵位置生成牌位卡片；每张 96×163dp，对齐网页 --scw/--sch。 */
    private void renderSlots() {
        LinearLayout slots = findViewById(R.id.slots);
        if (slots == null) return;
        slots.removeAllViews();
        int count = finalSpread == null ? 1 : finalSpread.positions.length;
        int colCount = count <= 3 ? count : (count <= 6 ? 3 : 4);
        int rows = (count + colCount - 1) / colCount;

        for (int r = 0; r < rows; r++) {
            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_HORIZONTAL);
            row.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            row.setPadding(0, 0, 0, dp(10));
            for (int c = 0; c < colCount; c++) {
                int idx = r * colCount + c;
                if (idx >= count) break;
                row.addView(buildSlot(idx));
            }
            slots.addView(row);
        }
    }

    private View buildSlot(int idx) {
        FrameLayout slot = new FrameLayout(this);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(96), dp(163));
        lp.setMargins(dp(4), 0, dp(4), 0);
        slot.setLayoutParams(lp);
        TextView num = new TextView(this);
        num.setText(String.format("%02d", idx + 1));
        num.setTextColor(c(R.color.gold_dim));
        num.setTextSize(11);
        num.setTypeface(Typeface.MONOSPACE);
        FrameLayout.LayoutParams nlp = new FrameLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        nlp.gravity = Gravity.TOP | Gravity.START;
        nlp.setMargins(dp(6), dp(5), 0, 0);
        slot.addView(num, nlp);

        if (idx < nextSlot && idx < drawn.size()) {
            DrawEngine.DrawnCard dc = drawn.get(idx);
            ImageView img = new ImageView(this);
            img.setScaleType(ImageView.ScaleType.CENTER_CROP);
            img.setBackgroundResource(R.drawable.card_bg);
            if (dc.reversed) img.setRotation(180f);
            FrameLayout.LayoutParams ilp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
            ilp.setMargins(0, dp(4), 0, dp(16));
            slot.addView(img, ilp);
            CardBitmap.load(this, dc.card.image, img, dp(96), dp(163));

            // 翻牌揭示：新抽出的牌从横向翻到正面
            img.setRotationY(90f);
            img.setAlpha(0f);
            img.animate().rotationY(0f).alpha(1f)
                .setStartDelay(idx * 80L)
                .setDuration(260).start();

            TextView name = new TextView(this);
            name.setText(dc.card.name + (dc.reversed ? " · 逆" : "")
                + (dc.positionName == null ? "" : "\n" + dc.positionName));
            name.setTextColor(c(R.color.text_2));
            name.setTextSize(10);
            name.setGravity(Gravity.CENTER);
            name.setMaxLines(2);
            FrameLayout.LayoutParams tlp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            tlp.gravity = Gravity.BOTTOM;
            slot.addView(name, tlp);
            slot.setBackgroundResource(R.drawable.card_bg);
        } else {
            TextView ph = new TextView(this);
            ph.setText((finalSpread != null && idx < finalSpread.positions.length
                ? finalSpread.positions[idx].name : "待抽"));
            ph.setTextColor(c(R.color.muted));
            ph.setTextSize(11);
            ph.setGravity(Gravity.CENTER);
            FrameLayout.LayoutParams plp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
            slot.addView(ph, plp);
            slot.setBackgroundResource(R.drawable.slot_border);
        }
        return slot;
    }

    private int c(int res) { return getResources().getColor(res, getTheme()); }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void updateCounter() {
        TextView counter = findViewById(R.id.counter);
        int expected = finalSpread == null ? 0 : finalSpread.positions.length;
        if (counter != null) counter.setText(nextSlot + " / " + expected
            + " · 从上面牌堆里点一张，或直接一键真随机");
    }

    private void goReading() {
        if (nextSlot == 0) {
            Toast.makeText(this, "先抽几张吧", Toast.LENGTH_SHORT).show();
            return;
        }
        List<DrawEngine.DrawnCard> picked =
            new ArrayList<>(drawn.subList(0, Math.min(nextSlot, drawn.size())));
        String[] names = new String[picked.size()];
        boolean[] rev = new boolean[picked.size()];
        for (int i = 0; i < picked.size(); i++) {
            names[i] = picked.get(i).card.name;
            rev[i] = picked.get(i).reversed;
        }
        Intent i = new Intent(this, ReadingActivity.class);
        i.putExtra("question", question);
        i.putExtra("spread", spreadName);
        i.putExtra("cardNames", names);
        i.putExtra("cardRev", rev);
        startActivity(i);
    }
}
