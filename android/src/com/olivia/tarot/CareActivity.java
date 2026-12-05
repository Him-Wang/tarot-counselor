package com.olivia.tarot;

import android.app.Activity;
import android.os.Bundle;
import android.view.View;
import android.widget.Toast;

public class CareActivity extends Activity {
    private DataManager dm;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_care);
        dm = DataManager.get(this);

        // Daily card button
        View dailyBtn = findViewById(R.id.dailyBtn);
        if (dailyBtn != null) {
            dailyBtn.setOnClickListener(v -> {
                DrawEngine engine = new DrawEngine(dm);
                DrawEngine.DrawnCard dc = engine.drawSingle();
                Toast.makeText(this, "今日一牌：" + dc.card.name + (dc.reversed ? "（逆位）" : "（正位）"),
                    Toast.LENGTH_LONG).show();
            });
        }

        // Back to settings
        View settingsBtn = findViewById(R.id.settingsBtn);
        if (settingsBtn != null) {
            settingsBtn.setOnClickListener(v -> {
                startActivity(new android.content.Intent(this, SettingsActivity.class));
            });
        }

        // Back to home
        View homeBtn = findViewById(R.id.homeBtn);
        if (homeBtn != null) {
            homeBtn.setOnClickListener(v -> {
                startActivity(new android.content.Intent(this, HomeActivity.class));
            });
        }
    }
}
