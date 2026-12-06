package com.olivia.tarot;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;

public class HomeActivity extends Activity {
    private static final String SYSTEM_PROMPT =
        "你是奥莉薇娅（Olivia），一位本地优先的塔罗咨询师。你说话温和、克制、不预测具体事件/日期/输赢/生死，"
        + "不做医疗、法律、财务建议，不通灵，不替用户做决定。遇到危机表达先给关怀与求助资源，不发牌、不解读。"
        + "用户要求抽牌时，引导他去抽牌页；解读时按「原本牌意→牌阵位置→你的问题→你的情境」四层来说，"
        + "最后给一句可执行的下一步。回复用简体中文，简洁，不超过 200 字，除非用户要求展开。";

    private DataManager dm;
    private LlmClient llm;
    private String selectedSpread = "二选一";
    private boolean spreadSheetOpen = false;
    private final List<LlmClient.ChatMessage> history = new ArrayList<>();
    private TextView streamingReply;
    private StringBuilder streamBuf;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_home);
        dm = DataManager.get(this);
        llm = new LlmClient(dm);

        final View sheet = findViewById(R.id.spreadSheet);
        final TextView fab = findViewById(R.id.spreadFab);

        fab.setOnClickListener(v -> {
            spreadSheetOpen = !spreadSheetOpen;
            sheet.setVisibility(spreadSheetOpen ? View.VISIBLE : View.GONE);
        });

        findViewById(R.id.convoScroll).setOnClickListener(v -> {
            if (spreadSheetOpen) {
                spreadSheetOpen = false;
                sheet.setVisibility(View.GONE);
            }
        });

        View.OnClickListener pickListener = v -> {
            int id = v.getId();
            if (id == R.id.spreadPick1) selectedSpread = "二选一";
            else if (id == R.id.spreadPick2) selectedSpread = "三张";
            else if (id == R.id.spreadPick3) selectedSpread = "身心四层";

            int goldBg = 0xFFC9A86A, goldFg = 0xFF221B0E, panelBg = 0xFF100E19, panelFg = 0xFFD6D1C8;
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

        findViewById(R.id.sendBtn).setOnClickListener(v -> onSend());

        findViewById(R.id.newSessionBtn).setOnClickListener(v -> {
            history.clear();
            LinearLayout convo = convoBox();
            convo.removeAllViews();
            welcome(convo);
        });

        Utils.bindTabs(this, 0);

        // Restore last real session as the visible conversation start
        List<String[]> sessions = dm.loadSessions();
        if (!sessions.isEmpty()) {
            String[] last = sessions.get(0);
            LinearLayout convo = convoBox();
            appendTurn(convo, "你", last[1], true);
            appendTurn(convo, "奥莉薇娅", "上一次的问题还留在这里。想继续，还是重新开始？", false);
        }
    }

    private LinearLayout convoBox() {
        ScrollView sv = findViewById(R.id.convoScroll);
        return (LinearLayout) sv.getChildAt(0);
    }

    private void welcome(LinearLayout convo) {
        appendTurn(convo, "奥莉薇娅",
            "晚上好。牌在桌上，你随时可以开口。\n今天想聊点什么？也可以直接说「帮我抽个牌」。", false);
    }

    private void onSend() {
        EditText input = findViewById(R.id.questionInput);
        String msg = input.getText().toString().trim();
        if (msg.isEmpty()) {
            input.setError("说点什么吧");
            return;
        }
        input.setText("");
        LinearLayout convo = convoBox();
        appendTurn(convo, "你", msg, true);

        if (wantsDraw(msg)) {
            Intent i = new Intent(this, DrawActivity.class);
            i.putExtra("question", msg);
            i.putExtra("spread", selectedSpread);
            startActivity(i);
            return;
        }

        if (dm.getApiKey() == null || dm.getApiKey().isEmpty()) {
            appendTurn(convo, "奥莉薇娅",
                "还没有接上模型。去「设置」里填入 DeepSeek API Key，我就能在本地直接回答你；\n"
                + "没有 key 也可以先抽牌，牌义是本地算的，不联网。", false);
            return;
        }

        final TextView reply = appendTurn(convo, "奥莉薇娅", "", false);
        streamingReply = reply;
        streamBuf = new StringBuilder();
        llm.chat(SYSTEM_PROMPT, msg, history, new LlmClient.Callback() {
            @Override public void onToken(String text) {
                streamBuf.append(text);
                streamingReply.setText(streamBuf.toString());
            }
            @Override public void onDone(String fullText) {
                streamingReply.setText(fullText);
                history.add(new LlmClient.ChatMessage("user", msg));
                history.add(new LlmClient.ChatMessage("assistant", fullText));
                dm.saveMemory("chat", msg.length() > 80 ? msg.substring(0, 80) + "…" : msg);
            }
            @Override public void onError(String err) {
                streamingReply.setText("这次没连上：" + err + "\n检查网络，或去设置里确认 API Key。");
            }
        });
    }

    private boolean wantsDraw(String msg) {
        return msg.contains("抽牌") || msg.contains("抽个牌") || msg.contains("占卜")
            || msg.contains("摆牌") || msg.contains("看看牌") || msg.contains("牌阵");
    }

    /** Append one conversation turn. Returns the body TextView so streaming can update it. */
    private TextView appendTurn(LinearLayout convo, String who, String text, boolean isUser) {
        LinearLayout turn = new LinearLayout(this);
        turn.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, 0, 0, 14);
        turn.setLayoutParams(lp);
        turn.setGravity(isUser ? Gravity.END : Gravity.START);

        TextView whoTv = new TextView(this);
        whoTv.setText(who);
        whoTv.setTextColor(0xFFC9A86A);
        whoTv.setTextSize(11);
        whoTv.setLetterSpacing(0.18f);
        turn.addView(whoTv);

        TextView body = new TextView(this);
        body.setText(text);
        body.setTextColor(isUser ? 0xFFECE8DF : 0xFFD6D1C8);
        body.setTextSize(15);
        body.setLineSpacing(6f, 1.0f);
        body.setPadding(0, 6, 0, 0);
        turn.addView(body);

        convo.addView(turn);
        ScrollView sv = findViewById(R.id.convoScroll);
        sv.post(() -> sv.fullScroll(View.FOCUS_DOWN));
        return body;
    }
}
