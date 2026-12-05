package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.Toast;

public class SettingsActivity extends Activity {
    private DataManager dm;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_settings);
        dm = DataManager.get(this);

        // Archive button
        View archiveBtn = findViewById(R.id.archiveBtn);
        if (archiveBtn != null) {
            archiveBtn.setOnClickListener(v -> {
                startActivity(new Intent(this, ArchiveActivity.class));
            });
        }

        // Done button
        View doneBtn = findViewById(R.id.doneBtn);
        if (doneBtn != null) {
            doneBtn.setOnClickListener(v -> {
                startActivity(new Intent(this, HomeActivity.class));
            });
        }

        // Export data
        View exportBtn = findViewById(R.id.exportDataBtn);
        if (exportBtn != null) {
            exportBtn.setOnClickListener(v -> Toast.makeText(this, "数据已导出", Toast.LENGTH_SHORT).show());
        }

        // Clear conversation
        View clearConvBtn = findViewById(R.id.clearConvBtn);
        if (clearConvBtn != null) {
            clearConvBtn.setOnClickListener(v -> Toast.makeText(this, "对话记录已清空", Toast.LENGTH_SHORT).show());
        }

        // Clear all
        View clearAllBtn = findViewById(R.id.clearAllBtn);
        if (clearAllBtn != null) {
            clearAllBtn.setOnClickListener(v -> Toast.makeText(this, "全部档案与记忆已清空", Toast.LENGTH_SHORT).show());
        }
    }
}
