package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ScrollView;
import android.widget.Toast;

public class HomeActivity extends Activity {
    private DataManager dm;
    private String selectedSpread = "二选一";
    private boolean spreadSheetOpen = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_home);
        dm = DataManager.get(this);

        // FAB toggle
        Button fab = findViewById(R.id.spreadFab);
        View sheet = findViewById(R.id.spreadSheet);
        fab.setOnClickListener(v -> {
            spreadSheetOpen = !spreadSheetOpen;
            sheet.setVisibility(spreadSheetOpen ? View.VISIBLE : View.GONE);
            fab.setText(spreadSheetOpen ? "▼" : "✦");
        });

        // Close sheet on outside click
        findViewById(R.id.convoScroll).setOnClickListener(v -> {
            if (spreadSheetOpen) {
                spreadSheetOpen = false;
                sheet.setVisibility(View.GONE);
                fab.setText("✦");
            }
        });

        // Spread pick
        View.OnClickListener pickListener = v -> {
            View parent = (View) v.getParent();
            if (parent != null && parent.getId() == R.id.spreadPick1) selectedSpread = "二选一";
            else if (parent != null && parent.getId() == R.id.spreadPick2) selectedSpread = "三张";
            else if (parent != null && parent.getId() == R.id.spreadPick3) selectedSpread = "身心四层";
            // Update visual state
            View p1 = findViewById(R.id.spreadPick1);
            View p2 = findViewById(R.id.spreadPick2);
            View p3 = findViewById(R.id.spreadPick3);
            p1.setBackgroundColor(0xFFC9A86A);
            ((android.widget.TextView)p1.findViewById(0)).setTextColor(0xFF221B0E);
            p2.setBackgroundColor(0x00000000);
            p3.setBackgroundColor(0x00000000);
            if (parent == p2) {
                p2.setBackgroundColor(0xFFC9A86A);
            } else if (parent == p3) {
                p3.setBackgroundColor(0xFFC9A86A);
            }
            Toast.makeText(this, "已选：" + selectedSpread, Toast.LENGTH_SHORT).show();
        };
        findViewById(R.id.spreadPick1).setOnClickListener(pickListener);
        findViewById(R.id.spreadPick2).setOnClickListener(pickListener);
        findViewById(R.id.spreadPick3).setOnClickListener(pickListener);

        // Send / go draw
        Button sendBtn = findViewById(R.id.sendBtn);
        sendBtn.setOnClickListener(v -> {
            EditText input = findViewById(R.id.messageInput);
            String msg = input.getText().toString().trim();
            if (msg.isEmpty()) {
                input.setError("说点什么吧");
                return;
            }
            Intent i = new Intent(this, DrawActivity.class);
            i.putExtra("question", msg);
            i.putExtra("spread", selectedSpread);
            startActivity(i);
        });

        // Go draw from tool links
        findViewById(R.id.goDrawBtn).setOnClickListener(v -> {
            Intent i = new Intent(this, DrawActivity.class);
            i.putExtra("spread", selectedSpread);
            startActivity(i);
        });

        // Spread icon in composer
        findViewById(R.id.spreadIconBtn).setOnClickListener(v -> {
            startActivity(new Intent(this, SpreadsActivity.class));
        });

        // Go draw from sheet
        findViewById(R.id.goDrawFromSheet).setOnClickListener(v -> {
            Intent i = new Intent(this, DrawActivity.class);
            i.putExtra("spread", selectedSpread);
            startActivity(i);
        });

        // New chat
        findViewById(R.id.newChatBtn).setOnClickListener(v -> {
            Toast.makeText(this, "新的一次对话", Toast.LENGTH_SHORT).show();
        });

        // Read aloud
        findViewById(R.id.readAloudBtn).setOnClickListener(v -> {
            Toast.makeText(this, "朗读（暂未实现）", Toast.LENGTH_SHORT).show();
        });
    }
}
