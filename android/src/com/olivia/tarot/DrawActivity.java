package com.olivia.tarot;

import android.app.Activity;
import android.graphics.Color;
import android.content.Intent;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;

public class DrawActivity extends Activity {
    private DataManager dm;
    private DrawEngine engine;
    private List<DrawEngine.DrawnCard> drawn = new ArrayList<>();
    private String question;
    private String spreadName;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_draw);
        dm = DataManager.get(this);
        engine = new DrawEngine(dm);

        question = getIntent().getStringExtra("question");
        spreadName = getIntent().getStringExtra("spread");

        Spread spread = dm.spreadByName(spreadName);
        if (spread == null) spread = dm.spreads.get(0);
        drawn = engine.draw(spread);

        TextView title = findViewById(R.id.spreadTitle);
        title.setText(spreadName + " · " + spread.positions.length + " 张牌");

        LinearLayout container = findViewById(R.id.cardsContainer);
        for (int i = 0; i < drawn.size(); i++) {
            DrawEngine.DrawnCard dc = drawn.get(i);
            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.VERTICAL);
            row.setPadding(0, 12, 0, 12);

            TextView cardName = new TextView(this);
            cardName.setText((dc.reversed ? "逆位 · " : "正位 · ") + dc.card.name);
            cardName.setTextColor(dc.reversed ? Color.parseColor("#c97070") : Color.parseColor("#c9a84c"));
            cardName.setTextSize(14);
            cardName.setTypeface(android.graphics.Typeface.SERIF);

            TextView posName = new TextView(this);
            posName.setText(dc.positionName);
            posName.setTextColor(Color.parseColor("#6b6b7b"));
            posName.setTextSize(12);
            posName.setPadding(0, 4, 0, 0);

            TextView meaning = new TextView(this);
            meaning.setText((dc.reversed ? dc.card.reversed : dc.card.upright));
            meaning.setTextColor(Color.parseColor("#a0a0b0"));
            meaning.setTextSize(13);
            meaning.setPadding(0, 8, 0, 0);

            row.addView(cardName);
            row.addView(posName);
            row.addView(meaning);
            container.addView(row);
        }

        findViewById(R.id.readingBtn).setOnClickListener(v ->
            startActivity(ReadingActivity.newIntent(this, question, spreadName, drawn)));

        findViewById(R.id.backBtn).setOnClickListener(v -> finish());
    }
}
