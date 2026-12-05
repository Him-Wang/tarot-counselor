package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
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
        drawn = engine.draw(spread);
        nextSlot = 0;

        updateCounter();

        // Random button
        findViewById(R.id.randomBtn).setOnClickListener(v -> {
            List<DrawEngine.DrawnCard> newDrawn = engine.draw(finalSpread);
            drawn.clear();
            drawn.addAll(newDrawn);
            nextSlot = drawn.size();
            Toast.makeText(this, "已随机抽 " + drawn.size() + " 张", Toast.LENGTH_SHORT).show();
            goReading();
        });

        // Undo button
        findViewById(R.id.undoBtn).setOnClickListener(v -> {
            if (nextSlot > 0) {
                nextSlot--;
                Toast.makeText(this, "撤回第 " + (nextSlot + 1) + " 张", Toast.LENGTH_SHORT).show();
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
    }

    private void updateCounter() {
        TextView counter = findViewById(R.id.counter);
        if (counter != null) {
            counter.setText(String.valueOf(Math.min(nextSlot, drawn.size())));
        }
    }

    private void goReading() {
        List<DrawEngine.DrawnCard> shown = drawn.subList(0, Math.min(nextSlot, drawn.size()));
        if (shown.isEmpty()) {
            Toast.makeText(this, "先抽几张吧", Toast.LENGTH_SHORT).show();
            return;
        }
        Intent i = ReadingActivity.newIntent(this, question, spreadName, new ArrayList<>(shown));
        startActivity(i);
    }
}
