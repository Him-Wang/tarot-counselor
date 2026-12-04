package com.olivia.tarot;

import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

public class SpreadsActivity extends Activity {
    private DataManager dm;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_spreads);
        dm = DataManager.get(this);

        LinearLayout container = findViewById(R.id.spreadsContainer);
        String lastCat = "";
        for (Spread s : dm.spreads) {
            if (!s.category.equals(lastCat)) {
                lastCat = s.category;
                TextView cat = new TextView(this);
                cat.setText(s.category);
                cat.setTextColor(Color.parseColor("#c9a84c"));
                cat.setTextSize(14);
                cat.setPadding(0, 16, 0, 8);
                container.addView(cat);
            }
            LinearLayout item = new LinearLayout(this);
            item.setOrientation(LinearLayout.VERTICAL);
            item.setPadding(0, 8, 0, 8);

            TextView name = new TextView(this);
            name.setText(s.name + "（" + s.positions.length + " 张牌）");
            name.setTextColor(Color.parseColor("#e8e6f0"));
            name.setTextSize(15);
            name.setTypeface(android.graphics.Typeface.SERIF);

            TextView desc = new TextView(this);
            desc.setText(s.desc);
            desc.setTextColor(Color.parseColor("#6b6b7b"));
            desc.setTextSize(12);
            desc.setPadding(0, 4, 0, 0);

            item.addView(name);
            item.addView(desc);
            container.addView(item);
        }

        findViewById(R.id.backBtn).setOnClickListener(v -> finish());
    }
}
