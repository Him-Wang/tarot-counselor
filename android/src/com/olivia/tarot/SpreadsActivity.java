package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.util.ArrayList;
import java.util.List;

public class SpreadsActivity extends Activity {
    private DataManager dm;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_spreads);
        dm = DataManager.get(this);

        // "开始抽牌" button (sp_side_draw)
        View goBtn = findViewById(R.id.sp_side_draw);
        if (goBtn != null) {
            goBtn.setOnClickListener(v -> {
                startActivity(new Intent(this, DrawActivity.class).putExtra("spread", "二选一"));
            });
        }

        Toast.makeText(this, "共 " + dm.spreads.size() + " 种牌阵", Toast.LENGTH_SHORT).show();
    }
}
