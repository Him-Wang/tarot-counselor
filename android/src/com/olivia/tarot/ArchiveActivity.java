package com.olivia.tarot;

import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

public class ArchiveActivity extends Activity {
    private DataManager dm;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_archive);
        dm = DataManager.get(this);

        LinearLayout container = findViewById(R.id.archiveContainer);
        for (String[] s : dm.loadSessions()) {
            LinearLayout item = new LinearLayout(this);
            item.setOrientation(LinearLayout.VERTICAL);
            item.setPadding(0, 8, 0, 8);

            TextView title = new TextView(this);
            title.setText(s[0]);
            title.setTextColor(Color.parseColor("#c9a84c"));
            title.setTextSize(15);
            title.setTypeface(android.graphics.Typeface.SERIF);

            TextView q = new TextView(this);
            q.setText(s[1]);
            q.setTextColor(Color.parseColor("#6b6b7b"));
            q.setTextSize(12);
            q.setPadding(0, 4, 0, 0);

            item.addView(title);
            item.addView(q);
            container.addView(item);
        }

        findViewById(R.id.backBtn).setOnClickListener(v -> finish());
    }
}
