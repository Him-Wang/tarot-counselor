package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;
import java.util.List;

public class HomeActivity extends Activity {
    private DataManager dm;
    private String selectedSpread = "二选一";
    private boolean spreadSheetOpen = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_home);
        dm = DataManager.get(this);

        final View sheet = findViewById(R.id.spreadSheet);
        final TextView fab = findViewById(R.id.spreadFab);

        // FAB toggle
        fab.setOnClickListener(v -> {
            spreadSheetOpen = !spreadSheetOpen;
            sheet.setVisibility(spreadSheetOpen ? View.VISIBLE : View.GONE);
        });

        // Close sheet on outside click
        findViewById(R.id.convoScroll).setOnClickListener(v -> {
            if (spreadSheetOpen) {
                spreadSheetOpen = false;
                sheet.setVisibility(View.GONE);
            }
        });

        // Spread pick (three options in the sheet)
        View.OnClickListener pickListener = v -> {
            int id = v.getId();
            if (id == R.id.spreadPick1) selectedSpread = "二选一";
            else if (id == R.id.spreadPick2) selectedSpread = "三张";
            else if (id == R.id.spreadPick3) selectedSpread = "身心四层";

            // Visual state: selected gold, others panel color
            int goldBg = 0xFFC9A86A, goldFg = 0xFF221B0E, panelBg = 0xFF100E19, panelFg = 0xFFD6D1C8;
            TextView p1 = findViewById(R.id.spreadPick1);
            TextView p2 = findViewById(R.id.spreadPick2);
            TextView p3 = findViewById(R.id.spreadPick3);
            int[] ids = {R.id.spreadPick1, R.id.spreadPick2, R.id.spreadPick3};
            for (int pid : ids) {
                TextView p = findViewById(pid);
                boolean on = (pid == id);
                p.setBackgroundColor(on ? goldBg : panelBg);
                p.setTextColor(on ? goldFg : panelFg);
            }
            Toast.makeText(this, "已选：" + selectedSpread, Toast.LENGTH_SHORT).show();
        };
        findViewById(R.id.spreadPick1).setOnClickListener(pickListener);
        findViewById(R.id.spreadPick2).setOnClickListener(pickListener);
        findViewById(R.id.spreadPick3).setOnClickListener(pickListener);

        // Send / go draw
        TextView sendBtn = findViewById(R.id.sendBtn);
        sendBtn.setOnClickListener(v -> {
            EditText input = findViewById(R.id.questionInput);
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

        // New session
        findViewById(R.id.newSessionBtn).setOnClickListener(v -> {
            Toast.makeText(this, "新的一次对话", Toast.LENGTH_SHORT).show();
        });

        // Bottom tab navigation with icons
        android.widget.LinearLayout bottomBar = findViewById(R.id.bottomBar);
        View.OnClickListener tabNav = v -> {
            int idx = bottomBar.indexOfChild(v);
            if (idx == 1) startActivity(new Intent(this, DrawActivity.class));
            else if (idx == 2) startActivity(new Intent(this, CareActivity.class));
            else if (idx == 3) startActivity(new Intent(this, ArchiveActivity.class));
            else if (idx == 4) startActivity(new Intent(this, SettingsActivity.class));
        };
        Utils.bindTabs(this, bottomBar, 0, tabNav);

        // Show last session question as conversation history (like PC UI turns)
        List<String[]> sessions = dm.loadSessions();
        if (!sessions.isEmpty()) {
            String[] last = sessions.get(0);
            android.widget.ScrollView sv = findViewById(R.id.convoScroll);
            android.widget.LinearLayout convo = (android.widget.LinearLayout) sv.getChildAt(0);
            android.widget.LinearLayout.LayoutParams lp =
                new android.widget.LinearLayout.LayoutParams(
                    android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                    android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
            lp.setMargins(0, 0, 0, 16);
            TextView day = new TextView(this);
            day.setText("十月的一个晚上");
            day.setTextColor(0xFF918B9F);
            day.setTextSize(11);
            day.setLayoutParams(lp);
            convo.addView(day);

            android.widget.LinearLayout turn = new android.widget.LinearLayout(this);
            turn.setOrientation(android.widget.LinearLayout.VERTICAL);
            turn.setLayoutParams(new android.widget.LinearLayout.LayoutParams(
                android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                android.widget.LinearLayout.LayoutParams.WRAP_CONTENT));
            turn.setPadding(0, 12, 0, 12);
            TextView who = new TextView(this);
            who.setText("你");
            who.setTextColor(0xFFC9A86A);
            who.setTextSize(11);
            turn.addView(who);
            TextView body = new TextView(this);
            body.setText(last[1]);
            body.setTextColor(0xFFD6D1C8);
            body.setTextSize(14);
            turn.addView(body);
            convo.addView(turn);

            TextView reply = new TextView(this);
            reply.setText("牌已经为你抽好了，往「抽牌」里看。");
            reply.setTextColor(0xFF918B9F);
            reply.setTextSize(12);
            reply.setPadding(0, 4, 0, 12);
            convo.addView(reply);
        }
    }
}
