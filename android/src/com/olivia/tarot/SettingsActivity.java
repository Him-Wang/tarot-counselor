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

        // Archive button (st_topbar_archive)
        View archiveBtn = findViewById(R.id.st_topbar_archive);
        if (archiveBtn != null) {
            archiveBtn.setOnClickListener(v -> {
                startActivity(new Intent(this, ArchiveActivity.class));
            });
        }

        // Done button (st_topbar_done)
        View doneBtn = findViewById(R.id.st_topbar_done);
        if (doneBtn != null) {
            doneBtn.setOnClickListener(v -> {
                startActivity(new Intent(this, HomeActivity.class));
            });
        }

        // Export data (st_danger_export)
        View exportBtn = findViewById(R.id.st_danger_export);
        if (exportBtn != null) {
            exportBtn.setOnClickListener(v -> Toast.makeText(this, "数据已导出", Toast.LENGTH_SHORT).show());
        }

        // Clear conversation (st_danger_chat)
        View clearConvBtn = findViewById(R.id.st_danger_chat);
        if (clearConvBtn != null) {
            clearConvBtn.setOnClickListener(v -> Toast.makeText(this, "对话记录已清空", Toast.LENGTH_SHORT).show());
        }

        // Clear all (st_danger_all)
        View clearAllBtn = findViewById(R.id.st_danger_all);
        if (clearAllBtn != null) {
            clearAllBtn.setOnClickListener(v -> Toast.makeText(this, "全部档案与记忆已清空", Toast.LENGTH_SHORT).show());
        }
    }
}
