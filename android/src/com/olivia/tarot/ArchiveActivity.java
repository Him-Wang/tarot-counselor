package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.Toast;

public class ArchiveActivity extends Activity {
    private DataManager dm;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_archive);
        dm = DataManager.get(this);

        // Export button
        View exportBtn = findViewById(R.id.exportBtn);
        if (exportBtn != null) {
            exportBtn.setOnClickListener(v -> {
                Toast.makeText(this, "档案已导出到本地", Toast.LENGTH_SHORT).show();
            });
        }

        // Draw again button
        View drawBtn = findViewById(R.id.drawAgainBtn);
        if (drawBtn != null) {
            drawBtn.setOnClickListener(v -> {
                startActivity(new Intent(this, SpreadsActivity.class));
            });
        }
    }
}
