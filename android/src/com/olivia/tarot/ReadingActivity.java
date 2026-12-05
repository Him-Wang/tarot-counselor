package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.Toast;

public class ReadingActivity extends Activity {
    private DataManager dm;

    public static Intent newIntent(Activity ctx, String question, String spreadName,
                                   java.util.List<DrawEngine.DrawnCard> drawn) {
        Intent i = new Intent(ctx, ReadingActivity.class);
        i.putExtra("question", question);
        i.putExtra("spread", spreadName);
        return i;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_reading);
        dm = DataManager.get(this);

        // Re-draw cards for the reading
        String spreadName = getIntent().getStringExtra("spread");
        Spread spread = dm.spreadByName(spreadName);
        if (spread == null) spread = dm.spreads.get(0);
        DrawEngine engine = new DrawEngine(dm);
        java.util.List<DrawEngine.DrawnCard> drawn = engine.draw(spread);

        // Save to archive
        String question = getIntent().getStringExtra("question");
        dm.saveSession("reading", question != null ? question : "", spreadName, drawn.toString());

        // "重新摆一次" → go back to draw
        View reshuffle = findViewById(R.id.reshuffleBtn);
        if (reshuffle != null) {
            reshuffle.setOnClickListener(v -> {
                startActivity(new Intent(this, DrawActivity.class).putExtra("spread", spreadName));
            });
        }

        // Bottom tab bar with icons
        android.widget.LinearLayout bar = (android.widget.LinearLayout) findViewById(R.id.bottomBar);
        Utils.bindTabs(this, bar, 1, v -> {
            int idx = bar.indexOfChild(v);
            if (idx == 0) startActivity(new Intent(this, HomeActivity.class));
            else if (idx == 2) startActivity(new Intent(this, ArchiveActivity.class));
            else if (idx == 3) startActivity(new Intent(this, SettingsActivity.class));
        });
    }
}
