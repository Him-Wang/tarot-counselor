package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.util.ArrayList;
import java.util.List;

public class DrawActivity extends Activity {
    private DataManager dm;
    private DrawEngine engine;
    private List<DrawEngine.DrawnCard> drawn = new ArrayList<>();
    private String question;
    private String spreadName;
    private Spread finalSpread;
    private int nextSlot = 0;

    private static final int[] SLOT_IDS = {
        R.id.slot1, R.id.slot2, R.id.slot3, R.id.slot4, R.id.slot5, R.id.slot6
    };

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
        renderSlots();

        findViewById(R.id.randomBtn).setOnClickListener(v -> {
            drawn = engine.draw(finalSpread);
            nextSlot = Math.min(drawn.size(), SLOT_IDS.length);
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

        updateCounter();

        Utils.bindTabs(this, 1);
    }

    /** Fill the six fixed slot frames with drawn cards (or empty placeholders). */
    private void renderSlots() {
        int n = Math.min(nextSlot, drawn.size());
        for (int i = 0; i < SLOT_IDS.length; i++) {
            FrameLayout slot = findViewById(SLOT_IDS[i]);
            if (slot == null) continue;
            slot.removeAllViews();
            slot.setBackgroundColor(Color.parseColor(i < n ? "#15121F" : "#100E19"));

            TextView num = new TextView(this);
            num.setText(String.format("%02d", i + 1));
            num.setTextColor(Color.parseColor("#C9A86A"));
            num.setTextSize(11);
            FrameLayout.LayoutParams nlp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT);
            nlp.setMargins(dp(8), dp(6), 0, 0);
            slot.addView(num, nlp);

            if (i < n) {
                DrawEngine.DrawnCard dc = drawn.get(i);
                ImageView img = new ImageView(this);
                img.setScaleType(ImageView.ScaleType.FIT_CENTER);
                FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(dp(60), dp(100));
                lp.gravity = Gravity.TOP | Gravity.CENTER_HORIZONTAL;
                lp.topMargin = dp(12);
                img.setLayoutParams(lp);
                if (dc.reversed) img.setRotation(180f);
                try {
                    String imgPath = dc.card.image.startsWith("cards/")
                        ? dc.card.image.substring(6) : dc.card.image;
                    android.graphics.Bitmap bmp =
                        android.graphics.BitmapFactory.decodeStream(getAssets().open(imgPath));
                    if (bmp != null) img.setImageBitmap(bmp);
                } catch (Exception ignored) {}
                slot.addView(img);

                TextView name = new TextView(this);
                name.setText(dc.card.name + (dc.reversed ? " · 逆" : ""));
                name.setTextColor(Color.parseColor("#ECE8DF"));
                name.setTextSize(10);
                name.setSingleLine(true);
                name.setEllipsize(android.text.TextUtils.TruncateAt.END);
                FrameLayout.LayoutParams tlp = new FrameLayout.LayoutParams(
                    FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.WRAP_CONTENT);
                tlp.gravity = Gravity.BOTTOM;
                tlp.setMargins(dp(4), 0, dp(4), dp(6));
                slot.addView(name, tlp);
            } else {
                TextView ph = new TextView(this);
                ph.setText("待抽");
                ph.setTextColor(Color.parseColor("#5C5670"));
                ph.setTextSize(11);
                FrameLayout.LayoutParams plp = new FrameLayout.LayoutParams(
                    FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT);
                plp.gravity = Gravity.CENTER;
                slot.addView(ph, plp);
            }
        }
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void updateCounter() {
        TextView counter = findViewById(R.id.counter);
        int expected = finalSpread == null ? 0 : finalSpread.positions.length;
        if (counter != null) counter.setText(nextSlot + " / " + expected);
    }

    private void goReading() {
        if (nextSlot == 0) {
            Toast.makeText(this, "先抽几张吧", Toast.LENGTH_SHORT).show();
            return;
        }
        List<DrawEngine.DrawnCard> picked = new ArrayList<>(drawn.subList(0, Math.min(nextSlot, drawn.size())));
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
