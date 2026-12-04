package com.olivia.tarot;

import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

public class CareActivity extends Activity {
    private DataManager dm;
    private DrawEngine engine;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_care);
        dm = DataManager.get(this);
        engine = new DrawEngine(dm);

        Button dailyBtn = findViewById(R.id.dailyBtn);
        dailyBtn.setOnClickListener(v -> {
            DrawEngine.DrawnCard dc = engine.drawSingle();
            TextView card = findViewById(R.id.dailyCard);
            card.setText("今日一牌：" + dc.card.name + (dc.reversed ? "（逆位）" : "（正位）")
                + "\n" + (dc.reversed ? dc.card.reversed : dc.card.upright));
            dm.saveMemory("daily", dc.card.name + (dc.reversed ? "逆" : "正") + " " + dc.card.name);
        });

        LinearLayout mem = findViewById(R.id.memoryContainer);
        for (String[] m : dm.loadMemory("daily")) {
            TextView tv = new TextView(this);
            tv.setText(m[0]);
            tv.setTextColor(Color.parseColor("#a0a0b0"));
            tv.setTextSize(13);
            tv.setPadding(0, 4, 0, 4);
            mem.addView(tv);
        }
        for (String[] m : dm.loadMemory("reading")) {
            TextView tv = new TextView(this);
            tv.setText(m[0].substring(0, Math.min(80, m[0].length())) + "…");
            tv.setTextColor(Color.parseColor("#6b6b7b"));
            tv.setTextSize(12);
            tv.setPadding(0, 4, 0, 4);
            mem.addView(tv);
        }

        findViewById(R.id.backBtn).setOnClickListener(v -> finish());
    }
}
