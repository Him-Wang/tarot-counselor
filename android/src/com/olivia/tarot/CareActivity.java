package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.TextView;
import android.widget.Toast;

public class CareActivity extends Activity {
    private DataManager dm;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_care);
        dm = DataManager.get(this);

        // Daily card button (cr_topbar_reminder)
        View dailyBtn = findViewById(R.id.cr_topbar_reminder);
        if (dailyBtn != null) {
            dailyBtn.setOnClickListener(v -> {
                DrawEngine engine = new DrawEngine(dm);
                DrawEngine.DrawnCard dc = engine.drawSingle();
                Toast.makeText(this, "今日一牌：" + dc.card.name + (dc.reversed ? "（逆位）" : "（正位）"),
                    Toast.LENGTH_LONG).show();
            });
        }

        // Back to home (cr_topbar_back)
        View homeBtn = findViewById(R.id.cr_topbar_back);
        if (homeBtn != null) {
            homeBtn.setOnClickListener(v -> finish());
        }

        // Side settings entry (cr_side_settings)
        View settingsBtn = findViewById(R.id.cr_side_settings);
        if (settingsBtn != null) {
            settingsBtn.setOnClickListener(v -> startActivity(new Intent(this, SettingsActivity.class)));
        }
    }
}
