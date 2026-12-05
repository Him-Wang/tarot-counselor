package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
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

public class DrawActivity extends Activity {
    private DataManager dm;
    private DrawEngine engine;
    private List<DrawEngine.DrawnCard> drawn = new ArrayList<>();
    private String question;
    private String spreadName;
    private int nextSlot = 0;

    private static final int MAX_SLOTS = 6;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_draw);
        dm = DataManager.get(this);
        engine = new DrawEngine(dm);

        question = getIntent().getStringExtra("question");
        spreadName = getIntent().getStringExtra("spread");
        if (spreadName == null) spreadName = "二选一";

        Spread spread = dm.spreadByName(spreadName);
        if (spread == null) spread = dm.spreads.get(0);
        final Spread finalSpread = spread;

        // Draw initial cards
        drawn = engine.draw(finalSpread);
        nextSlot = 0;
        renderSlots();

        // Random button
        findViewById(R.id.randomBtn).setOnClickListener(v -> {
            drawn = engine.draw(finalSpread);
            nextSlot = drawn.size();
            renderSlots();
            updateCounter();
            Toast.makeText(this, "已随机抽 " + drawn.size() + " 张", Toast.LENGTH_SHORT).show();
        });

        // Undo button
        findViewById(R.id.undoBtn).setOnClickListener(v -> {
            if (nextSlot > 0) {
                nextSlot--;
                renderSlots();
                updateCounter();
            } else {
                Toast.makeText(this, "还没有牌可以撤回", Toast.LENGTH_SHORT).show();
            }
        });

        // Ask button
        findViewById(R.id.askBtn).setOnClickListener(v -> goReading());

        // Change spread
        findViewById(android.R.id.text1).setOnClickListener(v ->
            startActivity(new Intent(this, SpreadsActivity.class)));

        updateCounter();

        // Bottom tab bar with icons
        Utils.bindTabs(this, findViewById(R.id.bottomBar), 1, v -> {
            int idx = ((LinearLayout) findViewById(R.id.bottomBar)).indexOfChild(v);
            if (idx == 0) startActivity(new Intent(this, HomeActivity.class));
            else if (idx == 2) startActivity(new Intent(this, ArchiveActivity.class));
            else if (idx == 3) startActivity(new Intent(this, SettingsActivity.class));
        });
    }

    private void renderSlots() {
        LinearLayout slots = findViewById(R.id.slots);
        slots.removeAllViews();
        int n = Math.min(nextSlot, drawn.size());
        for (int i = 0; i < n; i++) {
            final DrawEngine.DrawnCard dc = drawn.get(i);
            FrameLayout slot = new FrameLayout(this);
            slot.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 260));
            slot.setBackgroundColor(Color.parseColor("#100E19"));

            // Card face (rotated 180 if reversed)
            ImageView img = new ImageView(this);
            img.setScaleType(ImageView.ScaleType.FIT_CENTER);
            int dp = Math.round(100 * getResources().getDisplayMetrics().density);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp, dp * 178 / 100);
            lp.gravity = Gravity.CENTER;
            img.setLayoutParams(lp);
            if (dc.reversed) img.setRotation(180);
            try {
                String imgPath = dc.card.image.startsWith("cards/") ? dc.card.image.substring(6) : dc.card.image;
                android.graphics.Bitmap bmp = android.graphics.BitmapFactory.decodeStream(getAssets().open(imgPath));
                if (bmp != null) img.setImageBitmap(bmp);
            } catch (Exception ignored) {}
            slot.addView(img);

            // Slot number badge
            TextView num = new TextView(this);
            num.setText(String.format("%02d", i + 1));
            num.setTextColor(Color.parseColor("#C9A86A"));
            num.setTextSize(11);
            FrameLayout.LayoutParams nlp = new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT);
            nlp.setMargins(8, 6, 0, 0);
            num.setLayoutParams(nlp);
            slot.addView(num);

            slots.addView(slot);
        }
        // Empty state hint
        if (n == 0) {
            TextView hint = new TextView(this);
            hint.setText("点「一键真随机」开始抽牌");
            hint.setTextColor(Color.parseColor("#918B9F"));
            hint.setTextSize(13);
            slots.addView(hint);
        }
    }

    private void updateCounter() {
        TextView counter = findViewById(R.id.counter);
        if (counter != null) {
            counter.setText(Math.min(nextSlot, drawn.size()) + " / " + MAX_SLOTS);
        }
    }

    private void goReading() {
        if (nextSlot == 0) {
            Toast.makeText(this, "先抽几张吧", Toast.LENGTH_SHORT).show();
            return;
        }
        Intent i = ReadingActivity.newIntent(this, question, spreadName, new ArrayList<>(drawn.subList(0, nextSlot)));
        startActivity(i);
    }
}
